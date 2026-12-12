from django import forms


class ProcessEmailForm(forms.Form):
    email_text = forms.CharField(
        label="Email content",
        strip=False,
        max_length=200_000,
        widget=forms.Textarea(attrs={
            "rows": 18,
            "placeholder": "Paste the complete email here, including any From, To, CC, Subject, and Date headers you have.\n\nThe email body can span multiple lines.",
            "autocomplete": "off",
        }),
    )

    def clean_email_text(self):
        value = self.cleaned_data["email_text"]
        if not value.strip():
            raise forms.ValidationError("Paste the email content before processing.")
        return value
