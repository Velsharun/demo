from django.db.models import Prefetch
from django.http import JsonResponse
from django.views import View
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
from django.utils import timezone
from django.core.cache import cache
from django.db import transaction, models
import json

from .models import (
    Survey, SurveyResponse, Question, Choice, Answer
)


class NextQuestionView(View):

    CACHE_TTL = 300  # 5 минут

    @method_decorator(csrf_exempt)
    def dispatch(self, *args, **kwargs):
        return super().dispatch(*args, **kwargs)

    def _get_response(self, request, survey):

        if request.user.is_authenticated:
            user = request.user

            with transaction.atomic():
                response = (
                    SurveyResponse.objects
                    .select_for_update()
                    .filter(survey=survey, user=user, completed_at__isnull=True)
                    .first()
                )
                if not response:
                    response = SurveyResponse.objects.create(
                        survey=survey,
                        user=user,
                        session_key=''
                    )

        else:
            session_key = request.session.session_key
            if not session_key:
                request.session.create()
                session_key = request.session.session_key

            with transaction.atomic():
                response = (
                    SurveyResponse.objects
                    .select_for_update()
                    .filter(survey=survey, session_key=session_key, completed_at__isnull=True)
                    .first()
                )
                if not response:
                    response = SurveyResponse.objects.create(
                        survey=survey,
                        session_key=session_key
                    )

        return response

    def _load_questions(self, survey):

        cache_key = f"survey_questions_{survey.id}"
        data = cache.get(cache_key)
        if data:
            return data

        questions = (
            survey.questions
            .prefetch_related(
                Prefetch('choices', queryset=Choice.objects.order_by('order'))
            )
            .order_by('order')
        )

        result = [
            {
                "id": q.id,
                "text": q.text,
                "order": q.order,
                "choices": [
                    {"id": c.id, "text": c.text, "order": c.order}
                    for c in q.choices.all()
                ]
            }
            for q in questions
        ]

        cache.set(cache_key, result, self.CACHE_TTL)
        return result

    def _get_progress(self, survey, current_order):
        cache_key = f"survey_max_order_{survey.id}"
        max_order = cache.get(cache_key)

        if max_order is None:
            max_order = survey.questions.aggregate(models.Max('order'))['order__max'] or 0
            cache.set(cache_key, max_order, self.CACHE_TTL)

        if max_order == 0:
            return 100

        progress = round((current_order / max_order) * 100, 1)
        return min(100, max(progress, 0))

    def get(self, request, survey_id):
        survey = Survey.objects.only('id', 'title').filter(id=survey_id).first()
        if not survey:
            return JsonResponse({"error": "Опрос не найден"}, status=404)

        response = self._get_response(request, survey)

        if response.completed_at:
            return JsonResponse({
                "status": "completed",
                "message": "Опрос уже завершён"
            })

        questions = self._load_questions(survey)

        answered_ids = set(
            response.answers.values_list("question_id", flat=True)
        )

        next_question = None
        for q in questions:
            if q["id"] not in answered_ids:
                next_question = q
                break

        if not next_question:
            response.completed_at = timezone.now()
            response.save()

            return JsonResponse({
                "status": "completed",
                "message": "Опрос завершён. Спасибо за участие!"
            })

        response.current_question_order = next_question["order"]
        response.save(update_fields=["current_question_order"])

        cache.set(f"current_question_{response.id}", next_question["id"], 300)

        progress = self._get_progress(survey, next_question["order"])

        return JsonResponse({
            "status": "next_question",
            "survey_id": survey.id,
            "survey_title": survey.title,
            "response_id": response.id,
            "question": next_question,
            "progress": progress
        })

    def post(self, request, survey_id):
        try:
            payload = json.loads(request.body)
        except json.JSONDecodeError:
            return JsonResponse({"error": "Неверный JSON"}, status=400)

        response_id = payload.get("response_id")
        question_id = payload.get("question_id")
        answer_data = payload.get("answer")

        if not (response_id and question_id):
            return JsonResponse({"error": "Недостаточно данных"}, status=400)

        response = SurveyResponse.objects.only(
            "id", "survey_id"
        ).filter(id=response_id).first()

        if not response or response.survey_id != survey_id:
            return JsonResponse({"error": "Неверный response"}, status=400)

        question = Question.objects.only("id").filter(
            id=question_id, survey_id=survey_id
        ).first()

        if not question:
            return JsonResponse({"error": "Вопрос не найден"}, status=404)

        if Answer.objects.filter(response=response, question=question).exists():
            return JsonResponse({"error": "Ответ уже существует"}, status=400)

        expected_id = cache.get(f"current_question_{response.id}")
        if expected_id != question_id:
            return JsonResponse({"error": "Неверный порядок вопросов"}, status=400)

        answer = Answer(response=response, question=question)

        if answer_data:
            choice_id = answer_data.get("choice_id")
            text = answer_data.get("text", "").strip()

            if choice_id:
                if not Choice.objects.filter(id=choice_id, question=question).exists():
                    return JsonResponse({"error": "Вариант не найден"}, status=400)
                answer.selected_choice_id = choice_id
            elif text:
                answer.text_answer = text

        answer.save()

        cache.delete(f"current_question_{response.id}")
        cache.delete(f"user_answers_{response.id}")

        return JsonResponse({
            "status": "success",
            "message": "Ответ сохранён",
            "answer_id": answer.id
        })
