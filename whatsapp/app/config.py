import os

from pydantic import Field, TypeAdapter, model_validator

from .contracts import Strict, Template


class Settings(Strict):
    owner: str = Field("", pattern=r"^(?:\+1[2-9]\d{2}[2-9]\d{6})?$", repr=False)
    sender: str = Field("", pattern=r"^(?:\+[1-9]\d{7,14})?$", repr=False)
    phone_id: str = Field("", pattern=r"^\d*$")
    account_id: str = Field("", pattern=r"^\d*$")
    token: str = Field("", repr=False)
    database_url: str = Field("", repr=False)
    signing_key: str = Field("", repr=False)
    scheduler_key: str = Field("", repr=False)
    kv_url: str = ""
    support: str = Field("", max_length=120)
    graph_version: str = Field("", pattern=r"^(?:v\d+\.\d+)?$")
    chat: bool = False
    alerts: bool = False
    sample: bool = False
    registered: bool = False
    marketing: bool = False
    templates: list[Template] = Field(default_factory=list)

    @model_validator(mode="after")
    def check(self):
        if self.owner and self.owner == self.sender:
            raise ValueError("Sender must differ from owner")
        if self.chat or self.alerts or self.sample:
            if not all(
                (
                    self.owner,
                    self.sender,
                    self.phone_id,
                    self.account_id,
                    self.token.strip(),
                    self.database_url,
                    self.graph_version,
                    self.support.strip(),
                    len(self.signing_key) >= 32,
                )
            ):
                raise ValueError("Missing live service configuration")
            if self.registered and self.sample:
                raise ValueError("Sample mode is only for a test sender")
        if self.alerts:
            from .templates import eligible

            if (
                not self.kv_url.startswith("https://")
                or len(self.scheduler_key) < 32
                or self.scheduler_key == self.signing_key
            ):
                raise ValueError(
                    "Configure an HTTPS hint endpoint and distinct scheduling key"
                )
            if len({t.name for t in self.templates}) != len(self.templates) or not all(
                eligible(self.templates, k, self.marketing) for k in ("weekend", "race")
            ):
                raise ValueError("Require unique approved templates for both reminders")
        return self

    @classmethod
    def load(cls):
        values = {
            k: os.environ["WA_" + k.upper()]
            for k in cls.model_fields
            if "WA_" + k.upper() in os.environ
        }
        if "templates" in values:
            values["templates"] = TypeAdapter(list[Template]).validate_json(
                values["templates"]
            )
        settings = cls(**values)
        if (settings.chat or settings.alerts or settings.sample) and os.getenv(
            "OPENAI_API_KEY"
        ):
            raise ValueError("Remove the model key from chat and dispatch")
        return settings
