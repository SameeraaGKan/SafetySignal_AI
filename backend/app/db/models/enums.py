import enum


class UserRole(str, enum.Enum):
    patient = "patient"
    caregiver = "caregiver"
    healthcare_professional = "healthcare_professional"
    reviewer = "reviewer"
    admin = "admin"


class ConsentStatus(str, enum.Enum):
    not_requested = "not_requested"
    granted = "granted"
    declined = "declined"
    withdrawn = "withdrawn"


class ReporterType(str, enum.Enum):
    patient = "patient"
    caregiver = "caregiver"
    healthcare_professional = "healthcare_professional"
    hospital = "hospital"
    pharmacy = "pharmacy"
    field_team = "field_team"


class SourceChannel(str, enum.Enum):
    chat = "chat"
    manual_form = "manual_form"
    upload = "upload"


class SessionStatus(str, enum.Enum):
    active = "active"
    awaiting_user = "awaiting_user"
    completed = "completed"
    abandoned = "abandoned"


class ChatSender(str, enum.Enum):
    user = "user"
    agent = "agent"
    system = "system"


class ChatMessageType(str, enum.Enum):
    text = "text"
    question = "question"
    disclaimer = "disclaimer"
    emergency_warning = "emergency_warning"


class ReportStatus(str, enum.Enum):
    draft = "draft"
    submitted = "submitted"
    in_review = "in_review"
    needs_followup = "needs_followup"
    ready_for_review = "ready_for_review"
    approved = "approved"
    exported = "exported"


class SeriousnessFlag(str, enum.Enum):
    non_serious = "non_serious"
    serious = "serious"
    urgent = "urgent"


class CompletenessBand(str, enum.Enum):
    pv_ready = "pv_ready"
    minor_followup = "minor_followup"
    incomplete_usable = "incomplete_usable"
    needs_major_followup = "needs_major_followup"


class Sex(str, enum.Enum):
    male = "male"
    female = "female"
    other = "other"
    unknown = "unknown"


class AgeUnit(str, enum.Enum):
    years = "years"
    months = "months"
    days = "days"


class Outcome(str, enum.Enum):
    recovered = "recovered"
    recovering = "recovering"
    not_recovered = "not_recovered"
    recovered_with_sequelae = "recovered_with_sequelae"
    fatal = "fatal"
    unknown = "unknown"


class FollowUpStatus(str, enum.Enum):
    pending = "pending"
    answered = "answered"
    expired = "expired"
