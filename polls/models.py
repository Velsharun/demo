from django.db import models
from django.conf import settings


class Survey(models.Model):

    title = models.CharField(
        max_length=200,
        verbose_name='Название опроса'
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='created_surveys',
        verbose_name='Автор'
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='Дата создания'
    )

    class Meta:
        verbose_name = 'Опрос'
        verbose_name_plural = 'Опросы'
        ordering = ['-created_at']

    def __str__(self):
        return self.title


class Question(models.Model):

    QUESTION_TYPES = (
        ('single', 'Один вариант'),
        ('text', 'Текстовый ответ'),
    )

    survey = models.ForeignKey(
        Survey,
        on_delete=models.CASCADE,
        related_name='questions',
        verbose_name='Опрос'
    )
    text = models.TextField(verbose_name='Текст вопроса')
    order = models.PositiveIntegerField(
        default=0,
        verbose_name='Порядок',
        help_text='Чем меньше число, тем раньше в списке'
    )

    class Meta:
        verbose_name = 'Вопрос'
        verbose_name_plural = 'Вопросы'
        ordering = ['order', 'id']
        constraints = [
            models.UniqueConstraint(
                fields=['survey', 'order'],
                name='unique_question_order_per_survey'
            )
        ]
        indexes = [
            models.Index(fields=['survey']),
            models.Index(fields=['survey', 'order']),
        ]

    def __str__(self):
        return f"{self.order}. {self.text[:50]}..."


class Choice(models.Model):

    question = models.ForeignKey(
        Question,
        on_delete=models.CASCADE,
        related_name='choices',
        verbose_name='Вопрос'
    )
    text = models.CharField(
        max_length=500,
        verbose_name='Текст варианта ответа'
    )
    order = models.PositiveIntegerField(
        default=0,
        verbose_name='Порядок',
        help_text='Чем меньше число, тем раньше в списке'
    )

    class Meta:
        verbose_name = 'Вариант ответа'
        verbose_name_plural = 'Варианты ответов'
        ordering = ['order', 'id']
        constraints = [
            models.UniqueConstraint(
                fields=['question', 'order'],
                name='unique_choice_order_per_question'
            )
        ]
        indexes = [
            models.Index(fields=['question']),
            models.Index(fields=['question', 'order']),
        ]

    def __str__(self):
        return f"{self.order}. {self.text[:50]}..."


class SurveyResponse(models.Model):

    survey = models.ForeignKey(
        Survey,
        on_delete=models.CASCADE,
        related_name='responses',
        verbose_name='Опрос'
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='survey_responses',
        verbose_name='Пользователь'
    )
    started_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='Время начала'
    )
    completed_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name='Время завершения'
    )
    session_key = models.CharField(
        max_length=40,
        blank=True,
        verbose_name='Ключ сессии (для анонимных пользователей)'
    )
    current_question_order = models.PositiveIntegerField(
        default=0,
        verbose_name='Текущий порядковый номер вопроса'
    )

    class Meta:
        verbose_name = 'Ответ на опрос'
        verbose_name_plural = 'Ответы на опросы'
        ordering = ['-started_at']
        indexes = [
            models.Index(fields=['survey']),
            models.Index(fields=['survey', 'user', 'completed_at']),
            models.Index(fields=['survey', 'session_key', 'completed_at']),
            models.Index(fields=['completed_at']),
            models.Index(fields=['current_question_order']),
        ]

    def __str__(self):
        return f"Ответ на опрос '{self.survey.title}' от {self.started_at}"

    def get_next_question(self):
        next_question = self.survey.questions.filter(
            order__gt=self.current_question_order
        ).order_by('order').first()
        return next_question


class Answer(models.Model):

    response = models.ForeignKey(
        SurveyResponse,
        on_delete=models.CASCADE,
        related_name='answers',
        verbose_name='Ответ на опрос'
    )
    question = models.ForeignKey(
        Question,
        on_delete=models.CASCADE,
        related_name='answers',
        verbose_name='Вопрос'
    )
    selected_choice = models.ForeignKey(
        Choice,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='answers',
        verbose_name='Выбранный вариант'
    )
    text_answer = models.TextField(
        blank=True,
        verbose_name='Текстовый ответ'
    )
    answered_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='Время ответа'
    )

    class Meta:
        verbose_name = 'Ответ на вопрос'
        verbose_name_plural = 'Ответы на вопросы'
        constraints = [
            models.UniqueConstraint(
                fields=['response', 'question'],
                name='unique_answer_per_question_in_response'
            )
        ]
        indexes = [
            models.Index(fields=['response']),
            models.Index(fields=['question']),
            models.Index(fields=['response', 'question']),
            models.Index(fields=['selected_choice']),
        ]

    def __str__(self):
        return f"Выбран вариант: {self.selected_choice.text}" if self.selected_choice else 'Ответ не выбран'



class UserPermission(models.Model):

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='survey_permissions'
    )
    can_manage_surveys = models.BooleanField(
        default=False,
        verbose_name='Может создавать/редактировать опросы'
    )

    class Meta:
        verbose_name = 'Права пользователя'
        verbose_name_plural = 'Права пользователей'

    def __str__(self):
        return f"Права пользователя {self.user.username}"
