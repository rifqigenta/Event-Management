from django import forms

from .models import Event, Session, Track

DT_FORMAT = "%Y-%m-%dT%H:%M"


def dt_widget():
    return forms.DateTimeInput(attrs={"type": "datetime-local"}, format=DT_FORMAT)


class EventForm(forms.ModelForm):
    capacity = forms.IntegerField(min_value=1, label="Capacity")

    class Meta:
        model = Event
        fields = ["title", "description", "venue", "start_date", "end_date", "capacity"]
        widgets = {
            "start_date": dt_widget(),
            "end_date": dt_widget(),
            "description": forms.Textarea(attrs={"rows": 4}),
        }
        labels = {
            "title": "Title",
            "description": "Description",
            "venue": "Venue",
            "start_date": "Start",
            "end_date": "End",
        }

class TrackForm(forms.ModelForm):
    class Meta:
        model = Track
        fields = ["name", "description"]
        labels = {"name": "Track Name", "description": "Description"}
        widgets = {"description": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, event, **kwargs):
        super().__init__(*args, **kwargs)
        self.event = event

    def clean_name(self):
        name = self.cleaned_data["name"].strip()
        duplicate = Track.objects.filter(event=self.event, name__iexact=name)
        if self.instance.pk:
            duplicate = duplicate.exclude(pk=self.instance.pk)
        if duplicate.exists():
            raise forms.ValidationError("A track with this name already exists in this event.")
        return name

    def save(self, commit=True):
        self.instance.event = self.event
        return super().save(commit)


class SessionForm(forms.ModelForm):
    class Meta:
        model = Session
        fields = ["track", "speaker", "title", "description", "start_time", "end_time"]
        widgets = {
            "start_time": dt_widget(),
            "end_time": dt_widget(),
            "description": forms.Textarea(attrs={"rows": 3}),
        }
        labels = {
            "track": "Track",
            "speaker": "Speaker",
            "title": "Title",
            "description": "Description",
            "start_time": "Start",
            "end_time": "End",
        }

    def __init__(self, *args, event, **kwargs):
        super().__init__(*args, **kwargs)
        self.instance.event = event
        self.fields["track"].queryset = Track.objects.filter(event=event)