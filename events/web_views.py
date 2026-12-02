from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count, Prefetch, Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .models import Event, Registration, Session
from .services import RegistrationError, register_attendee


@login_required
def event_list(request):
    events = Event.objects.annotate(num_registrations=Count("registrations"))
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
    }
    return render(request, "events/event_detail.html", context)


@login_required
@require_POST
def register(request, pk):
    try:
        register_attendee(pk, request.user)
        messages.success(request, "Pendaftaran berhasil.")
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
    messages.success(request, "Pendaftaran dibatalkan.")
    return redirect("event_detail", pk=event_id)