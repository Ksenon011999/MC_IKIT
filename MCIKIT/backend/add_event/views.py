import logging

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.db import transaction
from django.db.models import Q
from django.http import HttpResponseForbidden, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.views.generic import CreateView, DetailView, ListView, UpdateView

from backend.users.models import EventOrganizer

from .forms import ChoiceForm, EventForm, ExtraInfoForm, UserAnswerForm
from .models import Choice, Event, EventRating, ExtraInfo, UserAnswer

logger = logging.getLogger(__name__)
User = get_user_model()


def add_event(request):
    return redirect("add_events:event_create")


def _answer_to_text(answer):
    """Приводит значение поля формы к строке для хранения в UserAnswer.answer."""
    if isinstance(answer, str):
        return answer
    if hasattr(answer, "value"):
        return str(answer.value)
    try:
        items = list(answer)
    except TypeError:
        return str(answer)
    return ", ".join(getattr(item, "value", str(item)) for item in items)


class EventListView(ListView):
    model = Event
    template_name = "events/event_list.html"
    context_object_name = "events"
    ordering = ["-event_date", "-event_time"]


class EventCreateView(LoginRequiredMixin, UserPassesTestMixin, CreateView):
    model = Event
    form_class = EventForm
    template_name = "events/event_create.html"

    def get_success_url(self):
        return reverse("add_events:event_detail_view", kwargs={"pk": self.object.pk})

    def form_valid(self, form):
        if not self.request.user.is_pro_user():
            messages.error(self.request, "Только ProUser могут создавать мероприятия")
            return redirect("add_events:event_list")

        try:
            with transaction.atomic():
                response = super().form_valid(form)
                event = self.object
                EventOrganizer.objects.get_or_create(
                    user=self.request.user,
                    event=event,
                    defaults={"added_by": self.request.user},
                )

                for organizer in form.cleaned_data.get("additional_organizers", []):
                    if organizer != self.request.user:
                        EventOrganizer.objects.get_or_create(
                            user=organizer,
                            event=event,
                            defaults={"added_by": self.request.user},
                        )

                # Открытые вопросы.
                open_questions = {}
                for key, value in self.request.POST.items():
                    if key.startswith("open_questions"):
                        parts = key.split("[")
                        index = int(parts[1].split("]")[0])
                        field = parts[2].split("]")[0]
                        open_questions.setdefault(index, {})[field] = value

                for question_data in open_questions.values():
                    ExtraInfo.objects.create(
                        event=event,
                        question=question_data["question"],
                        field_type="text",
                    )

                # Вопросы с вариантами ответов.
                choice_questions = {}
                for key, value in self.request.POST.items():
                    if key.startswith("choice_questions"):
                        parts = key.split("[")
                        index = int(parts[1].split("]")[0])
                        field = parts[2].split("]")[0]
                        question = choice_questions.setdefault(index, {"answers": []})
                        if field == "question":
                            question[field] = value
                        elif field == "answers":
                            answer_index = int(parts[3].split("]")[0])
                            while len(question["answers"]) <= answer_index:
                                question["answers"].append(None)
                            question["answers"][answer_index] = value

                for question_data in choice_questions.values():
                    extra_info = ExtraInfo.objects.create(
                        event=event,
                        question=question_data["question"],
                        field_type="choice",
                    )
                    for answer in question_data["answers"]:
                        if answer:
                            Choice.objects.create(extra_info=extra_info, value=answer)

                # Настройки команд.
                team_questions = {}
                for key, value in self.request.POST.items():
                    if key.startswith("team_questions"):
                        parts = key.split("[")
                        index = int(parts[1].split("]")[0])
                        field = parts[2].split("]")[0]
                        team_questions.setdefault(index, {})[field] = value

                for question_data in team_questions.values():
                    ExtraInfo.objects.create(
                        event=event,
                        field_type="team",
                        min_team_size=int(question_data["min_size"]),
                        max_team_size=int(question_data["max_size"]),
                    )
            return response
        except (IndexError, KeyError, TypeError, ValueError):
            logger.exception("Не удалось сохранить дополнительные вопросы мероприятия")
            messages.error(
                self.request,
                "Не удалось сохранить дополнительные вопросы. Проверьте введённые данные.",
            )
            return self.form_invalid(form)

    def test_func(self):
        return self.request.user.is_pro_user()


class EventUpdateView(LoginRequiredMixin, UserPassesTestMixin, UpdateView):
    model = Event
    form_class = EventForm
    template_name = "events/event_update.html"
    context_object_name = "event"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        event = self.get_object()
        # Гарантируем, что event всегда есть в контексте
        context["event"] = event
        # Форматируем дату и время для HTML-инпутов
        context["event_date"] = event.event_date.strftime("%Y-%m-%d") if event.event_date else ""
        context["event_time"] = event.event_time.strftime("%H:%M") if event.event_time else ""
        return context

    def get_success_url(self):
        messages.success(self.request, "Мероприятие успешно обновлено")
        return reverse_lazy("add_events:event_detail_view", kwargs={"pk": self.object.pk})

    def form_valid(self, form):
        event = self.object
        current_organizers = set(
            event.event_organizer_records.exclude(user=self.request.user).values_list(
                "user_id", flat=True
            )
        )
        new_organizers = {
            organizer.pk for organizer in form.cleaned_data.get("additional_organizers", [])
        }

        with transaction.atomic():
            response = super().form_valid(form)
            EventOrganizer.objects.filter(
                event=event,
                user_id__in=current_organizers - new_organizers,
            ).delete()
            EventOrganizer.objects.bulk_create(
                [
                    EventOrganizer(
                        user_id=organizer_id,
                        event=event,
                        added_by=self.request.user,
                    )
                    for organizer_id in new_organizers - current_organizers
                ],
                ignore_conflicts=True,
            )
        return response

    def test_func(self):
        event = self.get_object()
        if not event.is_user_organizer(self.request.user):
            messages.error(self.request, "Только организаторы могут редактировать мероприятие")
            return False
        return True


class EventParticipantsView(LoginRequiredMixin, UserPassesTestMixin, DetailView):
    model = Event
    template_name = "events/event_participants.html"

    def test_func(self):
        event = self.get_object()
        return event.is_user_organizer(self.request.user)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        event = self.get_object()

        # Получаем все команды для этого мероприятия
        teams = {}
        for answer in UserAnswer.objects.filter(
            extra_info__event=event, extra_info__field_type="team", is_team_captain=True
        ).select_related("user", "extra_info"):
            teams[answer.team_name] = {
                "captain": answer.user,
                "members": list(answer.team_members.all()),
                "answers": [],
            }

            # Добавляем ответы капитана
            captain_answers = UserAnswer.objects.filter(
                user=answer.user, extra_info__event=event
            ).exclude(extra_info__field_type="team")

            for ans in captain_answers:
                teams[answer.team_name]["answers"].append(
                    {
                        "question": ans.extra_info.question,
                        "answer": ans.answer,
                    }
                )

        # Получаем индивидуальных участников (не в командах)
        individual_participants = event.users_members.exclude(
            id__in=UserAnswer.objects.filter(
                extra_info__event=event, extra_info__field_type="team"
            ).values_list("user_id", flat=True)
        )

        context.update(
            {
                "teams": teams,
                "individual_participants": individual_participants,
            }
        )
        return context


@login_required
def toggle_registration(request, pk):
    if request.method == "POST":
        event = get_object_or_404(Event, pk=pk)
        if event.is_user_organizer(request.user):
            event.registration_closed = not event.registration_closed
            event.save()
            messages.success(
                request,
                "Регистрация успешно "
                + ("закрыта" if event.registration_closed else "возобновлена"),
            )
        else:
            messages.error(request, "Только организаторы могут управлять регистрацией")
        return redirect("add_events:event_detail_view", pk=pk)
    return HttpResponseForbidden()


def event_detail_view(request, pk):
    event = get_object_or_404(Event, pk=pk)
    user = request.user
    is_authenticated = user.is_authenticated
    is_organizer = is_authenticated and event.is_user_organizer(user)

    # Проверяем, зарегистрирован ли пользователь напрямую или как член команды.
    team_answer = None
    if is_authenticated:
        team_answer = UserAnswer.objects.filter(
            extra_info__event=event,
            team_members=user,
            extra_info__field_type="team",
        ).first()

    is_registered = is_authenticated and (
        event.users_members.filter(pk=user.pk).exists() or team_answer is not None
    )
    team_name = team_answer.team_name if team_answer else None
    registered_count = event.users_members.count()
    extra_infos = event.extra_info.all()

    available_users = User.objects.exclude(id=user.id) if is_authenticated else User.objects.none()

    form = None
    if extra_infos.exists() and not is_registered and is_authenticated:
        form = UserAnswerForm(extra_infos=extra_infos, user=user)

    participants_answers = {}
    all_answers = (
        UserAnswer.objects.filter(extra_info__event=event)
        .select_related("user", "extra_info")
        .prefetch_related("team_members")
    )

    for answer in all_answers:
        if answer.user_id is None:
            continue
        participants_answers.setdefault(answer.user_id, []).append(
            {
                "field_type": answer.extra_info.field_type,
                "question": answer.extra_info.question,
                "answer": answer.answer,
                **(
                    {
                        "is_team_captain": answer.is_team_captain,
                        "team_name": answer.team_name,
                        "team_members": list(answer.team_members.all()),
                    }
                    if answer.extra_info.field_type == "team"
                    else {}
                ),
            }
        )

    context = {
        "event": event,
        "is_organizer": is_organizer,
        "is_registered": is_registered,
        "registration_closed": event.registration_closed,
        "registered_count": registered_count,
        "extra_infos": extra_infos,
        "form": form,
        "available_users": available_users,
        "participants_answers": participants_answers,
        "team_name": team_name,
    }

    return render(request, "events/event_detail_view.html", context)


class RegistrationConflict(Exception):
    """Регистрация отклонена: закрыта, дубль или нет свободных мест."""

    def __init__(self, message, level=messages.ERROR):
        super().__init__(message)
        self.level = level


def _register_user(event_id, user, team_registrations, answers):
    """Сохраняет регистрацию одной транзакцией под блокировкой мероприятия.

    ``select_for_update`` блокирует строку мероприятия, поэтому проверка
    свободных мест и запись участников выполняются атомарно: параллельный
    запрос не может занять то же последнее место.
    """

    with transaction.atomic():
        event = Event.objects.select_for_update().get(pk=event_id)

        if event.registration_closed:
            raise RegistrationConflict("Регистрация закрыта")
        if event.is_user_registered(user):
            raise RegistrationConflict(
                "Вы уже зарегистрированы на это мероприятие", level=messages.INFO
            )

        candidate_ids = {user.pk}
        for _, _, team_members in team_registrations:
            candidate_ids.update(member.pk for member in team_members)

        registered_ids = set(event.users_members.values_list("pk", flat=True))
        new_participant_ids = candidate_ids - registered_ids
        if not event.has_free_slots(len(new_participant_ids)):
            raise RegistrationConflict("Достигнут лимит участников")

        event.users_members.add(user)

        for extra_info, team_name, team_members in team_registrations:
            all_team_members = [user, *team_members]
            captain_answer = UserAnswer.objects.create(
                user=user,
                extra_info=extra_info,
                is_team_captain=True,
                team_name=team_name,
            )
            captain_answer.team_members.set(all_team_members)

            for member in team_members:
                event.users_members.add(member)
                member_answer = UserAnswer.objects.create(
                    user=member,
                    extra_info=extra_info,
                    is_team_captain=False,
                    team_name=team_name,
                )
                member_answer.team_members.set(all_team_members)

        for extra_info, answer in answers:
            UserAnswer.objects.create(user=user, extra_info=extra_info, answer=answer)


@login_required
def event_register(request, pk):
    event = get_object_or_404(Event, pk=pk)
    detail_url = redirect("add_events:event_detail_view", pk=pk)

    if request.method != "POST":
        return detail_url

    # Быстрые проверки нужны только для понятного ответа: окончательные
    # проверки повторяются под блокировкой в _register_user.
    if event.registration_closed:
        messages.error(request, "Регистрация закрыта")
        return detail_url

    if event.is_user_registered(request.user):
        messages.info(request, "Вы уже зарегистрированы на это мероприятие")
        return detail_url

    if not event.has_free_slots():
        messages.error(request, "Достигнут лимит участников")
        return detail_url

    extra_infos = list(event.extra_info.all())

    # Без дополнительных вопросов регистрация выполняется одним действием.
    if not extra_infos:
        try:
            _register_user(event.pk, request.user, [], [])
        except RegistrationConflict as exc:
            messages.add_message(request, exc.level, str(exc))
        else:
            messages.success(request, "Вы успешно зарегистрировались на мероприятие")
        return detail_url

    if request.headers.get("X-Requested-With") != "XMLHttpRequest":
        messages.error(request, "Пожалуйста, заполните все необходимые поля")
        return detail_url

    form = UserAnswerForm(request.POST, extra_infos=extra_infos, user=request.user)
    if not form.is_valid():
        return JsonResponse({"errors": form.errors}, status=400)

    # Валидируем команды до открытия транзакции.
    team_registrations = []
    for extra_info in extra_infos:
        if extra_info.field_type != "team":
            continue

        team_name = form.cleaned_data.get(f"team_name_{extra_info.id}")
        team_members = list(form.cleaned_data.get(f"team_members_{extra_info.id}") or [])
        if not team_members:
            continue

        team_size = len(team_members) + 1
        min_size = extra_info.min_team_size or 1
        if not team_name:
            return JsonResponse({"error": "Укажите название команды"}, status=400)
        if team_size < min_size:
            return JsonResponse(
                {
                    "error": f"В команде должно быть не менее {min_size} участников (включая капитана)"
                },
                status=400,
            )
        if extra_info.max_team_size is not None and team_size > extra_info.max_team_size:
            return JsonResponse(
                {
                    "error": (
                        "В команде должно быть не более "
                        f"{extra_info.max_team_size} участников (включая капитана)"
                    )
                },
                status=400,
            )

        team_registrations.append((extra_info, team_name, team_members))

    answers = []
    for extra_info in extra_infos:
        if extra_info.field_type == "team":
            continue
        answer = form.cleaned_data.get(f"extra_{extra_info.id}")
        if answer:
            answers.append((extra_info, _answer_to_text(answer)))

    try:
        _register_user(event.pk, request.user, team_registrations, answers)
    except RegistrationConflict as exc:
        return JsonResponse({"error": str(exc)}, status=400)
    except Exception:
        logger.exception(
            "Ошибка при регистрации пользователя %s на мероприятие %s", request.user.pk, event.pk
        )
        return JsonResponse(
            {"error": "Произошла ошибка при регистрации. Пожалуйста, попробуйте еще раз."},
            status=500,
        )

    return JsonResponse(
        {"success": True, "message": "Вы успешно зарегистрировались на мероприятие"}
    )


@login_required
def add_extra_info(request, event_id):
    event = get_object_or_404(Event, pk=event_id)
    if not event.is_user_organizer(request.user):
        return HttpResponseForbidden("Только организаторы могут добавлять вопросы")

    if request.method == "POST":
        form = ExtraInfoForm(request.POST)
        if form.is_valid():
            extra_info = form.save(commit=False)
            extra_info.event = event

            # Если это командный вопрос, проверяем размеры команды
            if form.cleaned_data["field_type"] == "team":
                if not form.cleaned_data.get("min_team_size"):
                    form.add_error("min_team_size", "Укажите минимальный размер команды")
                    return render(
                        request,
                        "events/add_extra_info.html",
                        {"event": event, "form": form, "title": "Добавить дополнительный вопрос"},
                    )
                if not form.cleaned_data.get("max_team_size"):
                    form.add_error("max_team_size", "Укажите максимальный размер команды")
                    return render(
                        request,
                        "events/add_extra_info.html",
                        {"event": event, "form": form, "title": "Добавить дополнительный вопрос"},
                    )

            extra_info.save()

            # Если это вопрос с вариантами ответа, перенаправляем на страницу добавления вариантов
            if extra_info.field_type == "choice":
                return redirect("add_events:add_choice", extra_info_id=extra_info.id)
            return redirect("add_events:event_detail_view", pk=event_id)
    else:
        form = ExtraInfoForm()

    return render(
        request,
        "events/add_extra_info.html",
        {"event": event, "form": form, "title": "Добавить дополнительный вопрос"},
    )


@login_required
def event_unregister(request, pk):
    if request.method != "POST":
        return HttpResponseForbidden()

    event = get_object_or_404(Event, pk=pk)
    if event.is_user_registered(request.user):
        with transaction.atomic():
            event.users_members.remove(request.user)
            # Удаляем ответы пользователя и убираем его из состава команд.
            UserAnswer.objects.filter(user=request.user, extra_info__event=event).delete()
            team_answers = UserAnswer.objects.filter(
                extra_info__event=event,
                extra_info__field_type="team",
                team_members=request.user,
            )
            for answer in team_answers:
                answer.team_members.remove(request.user)
        messages.success(request, "Регистрация отменена")
    return redirect("add_events:event_detail_view", pk=pk)


@login_required
def event_delete(request, pk):
    if request.method == "POST":
        event = get_object_or_404(Event, pk=pk)
        if event.is_user_organizer(request.user):
            event.delete()
            messages.success(request, "Мероприятие успешно удалено")
            return redirect("main")
        return HttpResponseForbidden("У вас нет прав для удаления этого мероприятия")
    return HttpResponseForbidden()


@login_required
def get_pro_users(request):
    """Возвращает список ProUser в формате JSON"""
    pro_users = User.objects.filter(role__in=["pro_user", "super_user"]).values("id", "Name_User")
    return JsonResponse(list(pro_users), safe=False)


@login_required
def search_users(request):
    """Поиск пользователей по ФИО, логину или группе"""
    query = request.GET.get("q", "")
    if len(query) < 2:
        return JsonResponse({"users": []})

    users = (
        User.objects.exclude(id=request.user.id)
        .filter(
            Q(Name_User__icontains=query)
            | Q(username__icontains=query)
            | Q(Number_of_group__icontains=query)
        )
        .values("id", "Name_User", "username", "Number_of_group")[:10]
    )

    return JsonResponse(
        {
            "users": [
                {
                    "id": user["id"],
                    "Name_User": user["Name_User"],
                    "username": user["username"],
                    "Number_of_group": user["Number_of_group"],
                }
                for user in users
            ]
        }
    )


@login_required
def add_choice(request, extra_info_id):
    extra_info = get_object_or_404(ExtraInfo, id=extra_info_id)
    if not extra_info.event.is_user_organizer(request.user):
        return HttpResponseForbidden("Только организаторы могут изменять вопросы")

    if request.method == "POST":
        form = ChoiceForm(request.POST)
        if form.is_valid():
            choice = form.save(commit=False)
            choice.extra_info = extra_info
            choice.save()
            return redirect("add_events:event_detail_view", pk=extra_info.event_id)
    else:
        form = ChoiceForm()
    return render(request, "events/add_choice.html", {"form": form, "extra_info": extra_info})


@login_required
def delete_extra_info(request, extra_info_id):
    extra_info = get_object_or_404(ExtraInfo, id=extra_info_id)
    if request.method != "POST":
        return HttpResponseForbidden()
    if not extra_info.event.is_user_organizer(request.user):
        return HttpResponseForbidden("Только организаторы могут удалять вопросы")
    event_id = extra_info.event_id
    extra_info.delete()
    return redirect("add_events:event_detail_view", pk=event_id)


@login_required
def delete_choice(request, choice_id):
    choice = get_object_or_404(Choice, id=choice_id)
    if request.method != "POST":
        return HttpResponseForbidden()
    if not choice.extra_info.event.is_user_organizer(request.user):
        return HttpResponseForbidden("Только организаторы могут удалять варианты ответа")
    event_id = choice.extra_info.event_id
    choice.delete()
    return redirect("add_events:event_detail_view", pk=event_id)


@login_required
def add_review(request, pk):
    event = get_object_or_404(Event, pk=pk)

    # Проверяем, не оставлял ли уже пользователь отзыв
    existing_review = EventRating.objects.filter(user=request.user, event=event).first()

    if request.method == "POST":
        rating = request.POST.get("rating")
        likes = request.POST.get("likes", "").strip()
        dislikes = request.POST.get("dislikes", "").strip()

        # Валидация данных
        if not rating:
            messages.error(request, "Пожалуйста, укажите оценку")
            return redirect(reverse("add_events:add_review", kwargs={"pk": pk}))

        try:
            rating = int(rating)
            if rating < 1 or rating > 5:
                raise ValueError
        except ValueError:
            messages.error(request, "Оценка должна быть числом от 1 до 5")
            return redirect(reverse("add_events:add_review", kwargs={"pk": pk}))

        # Создаем или обновляем отзыв.
        try:
            if existing_review:
                existing_review.rating = rating
                existing_review.likes = likes or None
                existing_review.dislikes = dislikes or None
                existing_review.save()
                messages.success(request, "Ваш отзыв успешно обновлен!")
            else:
                EventRating.objects.create(
                    user=request.user,
                    event=event,
                    rating=rating,
                    likes=likes or None,
                    dislikes=dislikes or None,
                )
                messages.success(request, "Ваш отзыв успешно сохранен!")

            return redirect(reverse("add_events:event_reviews", kwargs={"pk": pk}))
        except Exception:
            logger.exception("Не удалось сохранить отзыв пользователя %s", request.user.pk)
            messages.error(request, "Произошла ошибка при сохранении отзыва")
            return redirect(reverse("add_events:add_review", kwargs={"pk": pk}))

    # Для GET запроса показываем форму
    context = {
        "event": event,
        "existing_review": existing_review,
        "user_review_exists": existing_review is not None,
    }
    return render(request, "events/add_review.html", context)


@login_required
def delete_review(request, review_id):
    if request.method != "POST":
        return HttpResponseForbidden()

    review = get_object_or_404(EventRating, id=review_id)
    event = review.event

    # Проверяем права: либо автор отзыва, либо организатор мероприятия
    if request.user != review.user and not event.is_user_organizer(request.user):
        messages.error(request, "У вас нет прав для удаления этого отзыва")
        return redirect("add_events:event_reviews", pk=event.id)

    review.delete()
    messages.success(request, "Отзыв успешно удален")
    return redirect("add_events:event_reviews", pk=event.id)


class EventReviewsView(DetailView):
    model = Event
    template_name = "events/event_reviews.html"
    context_object_name = "event"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        event = self.get_object()
        reviews = event.ratings.select_related("user").order_by("-timestamp")

        # Проверяем, может ли текущий пользователь оставить отзыв.
        user_can_review = False
        user_review_exists = False
        if self.request.user.is_authenticated:
            user_review_exists = reviews.filter(user=self.request.user).exists()
            user_can_review = (
                event.users_members.filter(pk=self.request.user.pk).exists()
                and not user_review_exists
            )

        context.update(
            {
                "reviews": reviews,
                "can_review": user_can_review,
                "user_review_exists": user_review_exists,
            }
        )
        return context
