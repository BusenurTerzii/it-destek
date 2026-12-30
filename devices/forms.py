from django import forms

from config.forms import add_bootstrap

from .models import Device


class DeviceForm(forms.ModelForm):
    class Meta:
        model = Device
        fields = ["asset_tag", "name", "type", "serial_number", "status"]
        error_messages = {"asset_tag": {"unique": "Bu demirbaş numarası zaten kayıtlı."}}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        assigned = Device.Status.ASSIGNED
        if self.instance.status == assigned:
            # Zimmetli cihazın durumu elle değişmez, önce iade alınır
            del self.fields["status"]
        else:
            self.fields["status"].choices = [c for c in Device.Status.choices if c[0] != assigned]
        add_bootstrap(self)

    def clean_asset_tag(self):
        # "it-001" ile "IT-001" aynı cihazdır
        return self.cleaned_data["asset_tag"].upper()
