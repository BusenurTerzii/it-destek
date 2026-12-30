from django import forms

from devices.models import Device
from devices.services import devices_of

from .models import Ticket


class TicketForm(forms.ModelForm):
    class Meta:
        model = Ticket
        fields = ["title", "description", "category", "device"]
        labels = {"title": "Sorun nedir?", "description": "Ne oluyor, ne zaman başladı?",
                  "device": "Hangi cihazda? (isteğe bağlı)"}
        widgets = {"description": forms.Textarea(attrs={"rows": 5})}

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        # Çalışan yalnızca kendi üzerindeki cihazları seçebilir
        device = self.fields["device"]
        device.queryset = (
            Device.objects.exclude(status=Device.Status.RETIRED) if user.is_agent else devices_of(user)
        )
        device.empty_label = "Cihazla ilgili değil"
        device.error_messages["invalid_choice"] = (
            "Bu cihaz artık üzerinizde görünmüyor. Cihazı yeniden seçin."
        )
        for name, field in self.fields.items():
            css = "form-select" if isinstance(field, forms.ChoiceField | forms.ModelChoiceField) else "form-control"
            field.widget.attrs["class"] = css + (" is-invalid" if name in self.errors else "")
