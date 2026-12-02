from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Count, Prefetch, ProtectedError, Q, RestrictedError
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods, require_POST

from .forms import EventForm, SessionForm, TrackForm
from .models import Event, Registration, Session
from .services import RegistrationError, register_attendee


def can_manage(user, event):
    return user.is_staff or event.created_by_id == user.id


def get_managed_event(request, pk):
    event = get_object_or_404(Event, pk=pk)
    if not can_manage(request.user, event):
        raise PermissionDenied
    return event


def form_page(request, form, title, cancel_url, submit_label="Save"):
    return render(
        request,
        "events/form.html",
        {"form": form, "title": title, "cancel_url": cancel_url, "submit_label": submit_label},
    )

@login_required
def event_list(request):
    events = Event.objects.annotate(num_registrations=Count("registrations")).order_by("start_date", "id")
    q = request.GET.get("q", "").strip()
    if q:
        events = events.filter(Q(title__icontains=q) | Q(venue__icontains=q))
    page = Paginator(events, 9).get_page(request.GET.get("page"))
    return render(request, "events/event_list.html", {"page": page, "q": q})


@login_required
def event_detail(request, pk):
    event = get_object_or_404(
        Event.objects.annotate(num_registrations=Count("registrations")), pk=pk
    )
    tracks = event.tracks.prefetch_related(
        Prefetch(
            "sessions",
            queryset=Session.objects.select_related("speaker").order_by("start_time"),
        )
    )
    context = {
        "event": event,
        "tracks": tracks,
        "available_seats": max(event.capacity - event.num_registrations, 0),
        "registration": Registration.objects.filter(
            event=event, attendee=request.user
        ).first(),
        "can_manage": can_manage(request.user, event),
    }
    return render(request, "events/event_detail.html", context)

@login_required
def event_create(request):
    form = EventForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        event = form.save(commit=False)
        event.created_by = request.user
        event.save()
        messages.success(request, "Event created.")
        return redirect("event_detail", pk=event.pk)
    return form_page(request, form, "Create Event", "/", "Create event")


@login_required
def event_edit(request, pk):
    event = get_managed_event(request, pk)
    form = EventForm(request.POST or None, instance=event)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Event updated.")
        return redirect("event_detail", pk=event.pk)
    return form_page(request, form, "Edit Event", f"/events/{event.pk}/")


@login_required
@require_http_methods(["GET", "POST"])
def event_delete(request, pk):
    event = get_managed_event(request, pk)
    if request.method == "POST":
        event.delete()
        messages.success(request, "Event deleted.")
        return redirect("event_list")
    return render(
        request,
        "events/confirm_delete.html",
        {
            "message": f'Delete event "{event.title}"? All tracks, sessions, and registrations associated with this event will also be deleted.',
            "cancel_url": f"/events/{event.pk}/",
        },
    )

@login_required
def track_create(request, event_pk):
    event = get_managed_event(request, event_pk)
    form = TrackForm(request.POST or None, event=event)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Track created.")
        return redirect("event_detail", pk=event.pk)
    return form_page(request, form, f"Add Track: {event.title}", f"/events/{event.pk}/")

@login_required
def session_create(request, event_pk):
    event = get_managed_event(request, event_pk)
    form = SessionForm(request.POST or None, event=event)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Session created.")
        return redirect("event_detail", pk=event.pk)
    return form_page(request, form, f"Add Session: {event.title}", f"/events/{event.pk}/")


@login_required
def session_edit(request, pk):
    session = get_object_or_404(Session.objects.select_related("event"), pk=pk)
    if not can_manage(request.user, session.event):
        raise PermissionDenied
    form = SessionForm(request.POST or None, instance=session, event=session.event)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Session updated.")
        return redirect("event_detail", pk=session.event_id)
    return form_page(request, form, "Edit Session", f"/events/{session.event_id}/")


@login_required
@require_http_methods(["GET", "POST"])
def session_delete(request, pk):
    session = get_object_or_404(Session.objects.select_related("event"), pk=pk)
    if not can_manage(request.user, session.event):
        raise PermissionDenied
    if request.method == "POST":
        session.delete()
        messages.success(request, "Session deleted.")
        return redirect("event_detail", pk=session.event_id)
    return render(
        request,
        "events/confirm_delete.html",
        {
            "message": f'Delete session "{session.title}"?',
            "cancel_url": f"/events/{session.event_id}/",
        },
    )

@login_required
@require_POST
def register(request, pk):
    try:
        register_attendee(pk, request.user)
        messages.success(request, "Registration successful.")
    except Event.DoesNotExist:
        raise Http404
    except RegistrationError as exc:
        messages.error(request, str(exc))
    return redirect("event_detail", pk=pk)


@login_required
@require_POST
def cancel_registration(request, pk):
    registration = get_object_or_404(Registration, pk=pk, attendee=request.user)
    event_id = registration.event_id
    registration.delete()
    messages.success(request, "Registration canceled.")
    return redirect("event_detail", pk=event_id)