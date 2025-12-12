import random
import string
from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from django.utils import timezone
from datetime import timedelta
from polls.models import Survey, Question, Choice, SurveyResponse, Answer, UserPermission


class Command(BaseCommand):
    help = 'Генерирует тестовые данные для системы опросов'

    def add_arguments(self, parser):
        parser.add_argument(
            '--users',
            type=int,
            default=1000,
            help='Количество пользователей для генерации (по умолчанию: 1000)'
        )
        parser.add_argument(
            '--surveys',
            type=int,
            default=100,
            help='Количество опросов для генерации (по умолчанию: 100)'
        )
        parser.add_argument(
            '--responses-per-user',
            type=int,
            default=5,
            help='Среднее количество опросов на пользователя (по умолчанию: 5)'
        )

    def _generate_random_string(self, length=10, prefix=''):
        """Генерация случайной строки"""
        letters = string.ascii_letters
        return f"{prefix}{''.join(random.choice(letters) for _ in range(length))}"

    def _generate_question_text(self):
        """Генерация текста вопроса"""
        questions = [
            "Как часто вы используете наш продукт?",
            "Насколько вы довольны качеством нашего сервиса?",
            "Какова вероятность, что вы порекомендуете нас друзьям?",
            "Как вы оцениваете ценность для денег?",
            "Удовлетворены ли вы скоростью обслуживания?",
            "Насколько легко использовать наш продукт?",
            "Как вы оцениваете качество поддержки?",
            "Что вы думаете о нашем дизайне?",
            "Насколько функциональность соответствует вашим потребностям?",
            "Что бы вы хотели улучшить в нашем продукте?",
            "Как вы узнали о нашем продукте?",
            "Что для вас было самым важным при выборе?",
            "Насколько вы удовлетворены последними обновлениями?",
            "Как вы оцениваете надежность нашего продукта?",
            "Что думаете о наших ценах по сравнению с конкурентами?",
        ]
        return random.choice(questions)

    def _generate_choice_texts(self):
        """Генерация вариантов ответов"""
        choice_sets = [
            ["Ежедневно", "Несколько раз в неделю", "Раз в неделю", "Раз в месяц", "Редко"],
            ["Очень доволен", "Доволен", "Нейтрально", "Не доволен", "Очень не доволен"],
            ["Определенно порекомендую", "Вероятно порекомендую", "Может быть", "Вероятно не порекомендую",
             "Определенно не порекомендую"],
            ["Отличное соотношение", "Хорошее соотношение", "Нейтрально", "Плохое соотношение",
             "Очень плохое соотношение"],
            ["Очень быстро", "Быстро", "Средне", "Медленно", "Очень медленно"],
        ]
        return random.choice(choice_sets)

    def _generate_survey_title(self):
        """Генерация названия опроса"""
        topics = [
            "Удовлетворенность продуктом",
            "Оценка качества обслуживания",
            "Исследование рынка",
            "Обратная связь от клиентов",
            "Оценка пользовательского опыта",
            "Маркетинговое исследование",
            "Оценка нового функционала",
            "Сбор отзывов о сайте",
            "Исследование предпочтений пользователей",
            "Оценка цены и качества",
        ]
        adjectives = ["Полное", "Детальное", "Быстрое", "Глубокое", "Краткое", "Ежеквартальное", "Годовое"]
        return f"{random.choice(adjectives)} {random.choice(topics)} #{random.randint(1000, 9999)}"

    def handle(self, *args, **options):
        total_users = options['users']
        total_surveys = options['surveys']
        responses_per_user = options['responses_per_user']

        self.stdout.write(self.style.SUCCESS(
            f'Генерация тестовых данных:\n'
            f'  - Пользователей: {total_users}\n'
            f'  - Опросов: {total_surveys}\n'
            f'  - Среднее количество опросов на пользователя: {responses_per_user}'
        ))

        self.stdout.write('\n1. Создание пользователей...')
        users = []
        for i in range(1, total_users + 1):
            username = f'testuser_{i}'
            email = f'user{i}@example.com'

            user, created = User.objects.get_or_create(
                username=username,
                defaults={
                    'email': email,
                    'password': 'testpass123',
                    'first_name': f'Test{i}',
                    'last_name': f'User{i}',
                }
            )

            if created:
                user.set_password('testpass123')
                user.save()

            users.append(user)

            if i % 100 == 0:
                self.stdout.write(f'   Создано пользователей: {i}/{total_users}')

        self.stdout.write('\n2. Назначение прав пользователям...')
        managers_count = total_users // 20  # 5% пользователей могут управлять опросами
        for i in range(managers_count):
            user = users[i]
            UserPermission.objects.get_or_create(
                user=user,
                defaults={'can_manage_surveys': True}
            )

        self.stdout.write(f'   Пользователей с правами управления: {managers_count}')

        self.stdout.write('\n3. Создание опросов...')
        surveys = []
        manager_users = users[:managers_count]

        for i in range(total_surveys):
            author = random.choice(manager_users)
            survey = Survey.objects.create(
                title=self._generate_survey_title(),
                author=author,
                created_at=timezone.now() - timedelta(days=random.randint(1, 365))
            )
            surveys.append(survey)

            questions_count = random.randint(10, 20)
            for q_order in range(1, questions_count + 1):
                question = Question.objects.create(
                    survey=survey,
                    text=self._generate_question_text(),
                    order=q_order
                )

                choices_count = random.randint(3, 7)
                choice_texts = self._generate_choice_texts()

                for c_order in range(1, choices_count + 1):
                    choice_text = choice_texts[min(c_order - 1, len(choice_texts) - 1)]
                    Choice.objects.create(
                        question=question,
                        text=f"{choice_text}",
                        order=c_order
                    )

            if i % 10 == 0:
                self.stdout.write(f'   Создано опросов: {i}/{total_surveys}')

        self.stdout.write('\n4. Создание прохождений опросов...')
        total_responses = total_users * responses_per_user
        responses_created = 0

        active_surveys = surveys[:int(len(surveys) * 0.7)]

        for user in users:
            user_response_count = random.randint(
                max(1, responses_per_user - 2),
                responses_per_user + 2
            )

            user_surveys = random.sample(
                active_surveys,
                min(user_response_count, len(active_surveys))
            )

            for survey in user_surveys:
                response = SurveyResponse.objects.create(
                    survey=survey,
                    user=user,
                    started_at=timezone.now() - timedelta(
                        days=random.randint(1, 30),
                        hours=random.randint(1, 23),
                        minutes=random.randint(1, 59)
                    )
                )

                if random.random() < 0.8:  # Завершаем 80% опросов
                    response.completed_at = response.started_at + timedelta(
                        minutes=random.randint(1, 30)
                    )
                    response.save()

                    questions = survey.questions.all().order_by('order')
                    for question in questions:
                        choices = list(question.choices.all())
                        selected_choice = random.choice(choices) if random.random() < 0.9 else None

                        Answer.objects.create(
                            response=response,
                            question=question,
                            selected_choice=selected_choice,
                            answered_at=response.started_at + timedelta(
                                seconds=random.randint(1, 300)
                            )
                        )

                responses_created += 1

                if responses_created % 1000 == 0:
                    self.stdout.write(f'   Создано прохождений: {responses_created}/{total_responses}')

        self.stdout.write('\n' + '=' * 50)
        self.stdout.write(self.style.SUCCESS('Генерация данных завершена!'))
        self.stdout.write(f'   Всего пользователей: {User.objects.count()}')
        self.stdout.write(f'   Всего опросов: {Survey.objects.count()}')
        self.stdout.write(f'   Всего вопросов: {Question.objects.count()}')
        self.stdout.write(f'   Всего вариантов ответов: {Choice.objects.count()}')
        self.stdout.write(f'   Всего прохождений опросов: {SurveyResponse.objects.count()}')
        self.stdout.write(f'   Всего ответов на вопросы: {Answer.objects.count()}')
        self.stdout.write('=' * 50)
