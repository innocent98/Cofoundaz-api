import enum


class UserStatus(enum.StrEnum):
    pending_verification = "pending_verification"
    active = "active"
    locked = "locked"
    disabled = "disabled"


class MfaType(enum.StrEnum):
    none = "none"
    totp = "totp"
    sms = "sms"


class BusinessModel(enum.StrEnum):
    b2b = "b2b"
    b2c = "b2c"
    b2b2c = "b2b2c"
    marketplace = "marketplace"
    hardware = "hardware"
    services = "services"


class StartupStage(enum.StrEnum):
    idea = "idea"
    validation = "validation"
    build = "build"
    launch = "launch"
    growth = "growth"
    scale = "scale"


class MembershipRole(enum.StrEnum):
    founder = "founder"
    team_member = "team_member"
    mentor = "mentor"
    accountant = "accountant"
    legal_advisor = "legal_advisor"
    business_consultant = "business_consultant"
    investor = "investor"


# Module access sets, single-sourced so the dashboard KPI tiles can't drift from the module
# routes they summarise (an investor must not read revenue off the dashboard when the Finance
# route itself would 403 them).
FINANCE_ROLES: frozenset[MembershipRole] = frozenset(
    {MembershipRole.founder, MembershipRole.team_member, MembershipRole.accountant}
)
MARKETING_ROLES: frozenset[MembershipRole] = frozenset(
    {MembershipRole.founder, MembershipRole.team_member}
)
# Investor Readiness (D-IR-4): founder and team member read; only the founder spends AI budget
# or edits inputs. Everyone else is 403 until a Funding data-room share exists.
READINESS_READ_ROLES: frozenset[MembershipRole] = frozenset(
    {MembershipRole.founder, MembershipRole.team_member}
)
READINESS_WRITE_ROLES: frozenset[MembershipRole] = frozenset({MembershipRole.founder})
# Marketplace (D-MP-L1): founders and team members browse; money and acceptance (later slices) are
# the founder's alone.
MARKETPLACE_ROLES: frozenset[MembershipRole] = frozenset(
    {MembershipRole.founder, MembershipRole.team_member}
)
# Funding Hub (D-FUND-5): the pipeline, data room, grants and analytics are founder + team member.
# The cap table and term sheets (later slices) get their own founder-only set.
FUNDING_ROLES: frozenset[MembershipRole] = frozenset(
    {MembershipRole.founder, MembershipRole.team_member}
)
# D-FUND-5: equity is the most sensitive data in the product, so the cap table (and term sheets) are
# founder only. Team members get 403, as does every other role.
CAP_TABLE_ROLES: frozenset[MembershipRole] = frozenset({MembershipRole.founder})
TERM_SHEET_ROLES: frozenset[MembershipRole] = CAP_TABLE_ROLES  # D-FUND-5: offers are founder only
SALES_ROLES: frozenset[MembershipRole] = frozenset(
    {MembershipRole.founder, MembershipRole.team_member}
)
# D1/D4: the legal module's reader set. A legal advisor reads all three Slice 1 surfaces and
# writes none of them. One definition, shared by the routes and the notification AUDIENCE map, so
# a reminder naming a filing can never reach a role the route itself would 403.
LEGAL_ROLES: frozenset[MembershipRole] = frozenset(
    {MembershipRole.founder, MembershipRole.team_member, MembershipRole.legal_advisor}
)
# D-MIS-8: Today's Mission reads (and the AI briefing, which is built from the same workspace
# data) are founder + team member only. One definition, shared by routes, search and notifications.
MISSION_ROLES: frozenset[MembershipRole] = frozenset(
    {MembershipRole.founder, MembershipRole.team_member}
)
BRIEFING_ROLES: frozenset[MembershipRole] = MISSION_ROLES
# D-ASM-1: assessment answers, narrative and completion are founder business data. Single-sourced
# for the assessment routes, the dashboard calibration block and the activity feed.
ASSESSMENT_ROLES: frozenset[MembershipRole] = frozenset(
    {MembershipRole.founder, MembershipRole.team_member}
)
# D-DOC-1: until per-person grants land (BE-B), every Documents read and write (documents, files,
# shares, signature requests, templates) is founder + team member only. Single-sourced for routes,
# search, activity and notifications so none can drift from the route gate.
DOCUMENT_ROLES: frozenset[MembershipRole] = frozenset(
    {MembershipRole.founder, MembershipRole.team_member}
)
# Idea Brief (D-IDEA-2): every member reads it, like the Business Builder canvases it feeds;
# founders and team members edit it.
IDEA_BRIEF_READ_ROLES: frozenset[MembershipRole] = frozenset(MembershipRole)
IDEA_BRIEF_WRITE_ROLES: frozenset[MembershipRole] = frozenset(
    {MembershipRole.founder, MembershipRole.team_member}
)


class MembershipStatus(enum.StrEnum):
    active = "active"
    suspended = "suspended"
    removed = "removed"


class JobStatus(enum.StrEnum):
    queued = "queued"
    running = "running"
    succeeded = "succeeded"
    failed = "failed"
    cancelled = "cancelled"


class AuthTokenPurpose(enum.StrEnum):
    email_verification = "email_verification"
    # nosec B105 - an enum member naming a token PURPOSE, not a password value.
    password_reset = "password_reset"  # nosec B105


class OAuthProvider(enum.StrEnum):
    google = "google"
    apple = "apple"


class InvitationStatus(enum.StrEnum):
    pending = "pending"
    accepted = "accepted"
    expired = "expired"
    revoked = "revoked"
    declined = "declined"


class AssessmentType(enum.StrEnum):
    initial = "initial"
    quarterly = "quarterly"


class AssessmentStatus(enum.StrEnum):
    in_progress = "in_progress"
    completed = "completed"
    abandoned = "abandoned"


class Dimension(enum.StrEnum):
    product = "product"
    market = "market"
    money = "money"
    legal = "legal"
    team = "team"


class RecommendationEffort(enum.StrEnum):
    low = "low"
    medium = "medium"
    high = "high"


class RecommendationStatus(enum.StrEnum):
    pending = "pending"
    accepted = "accepted"
    dismissed = "dismissed"


class RoadmapStatus(enum.StrEnum):
    todo = "todo"
    in_progress = "in_progress"
    done = "done"


class TaskEffort(enum.StrEnum):
    small = "small"
    medium = "medium"
    large = "large"


class MissionStatus(enum.StrEnum):
    pending = "pending"
    complete = "complete"


class MissionTaskStatus(enum.StrEnum):
    todo = "todo"
    done = "done"
    snoozed = "snoozed"
    rejected = "rejected"


class CanvasType(enum.StrEnum):
    business_model = "business_model"
    lean = "lean"
    value_prop = "value_prop"
    mission_vision = "mission_vision"
    swot = "swot"


class RecordKind(enum.StrEnum):
    persona = "persona"
    revenue_stream = "revenue_stream"
    competitor = "competitor"
    pricing = "pricing"


class ThreatLevel(enum.StrEnum):
    low = "low"
    medium = "medium"
    high = "high"


class PricingModelType(enum.StrEnum):
    subscription = "subscription"
    one_time = "one_time"
    usage = "usage"
    freemium = "freemium"
    tiered = "tiered"


class SuggestionOp(enum.StrEnum):
    canvas_update = "canvas_update"
    record_create = "record_create"
    record_update = "record_update"
    record_delete = "record_delete"


class SuggestionStatus(enum.StrEnum):
    pending = "pending"
    approved = "approved"
    rejected = "rejected"


class JournalMood(enum.StrEnum):
    rough = "rough"
    meh = "meh"
    okay = "okay"
    good = "good"
    great = "great"


class DocumentKind(enum.StrEnum):
    business_plan = "business_plan"
    pitch_deck = "pitch_deck"
    financial_model = "financial_model"
    meeting_notes = "meeting_notes"
    one_pager = "one_pager"
    # Legal drafts (D-DOC-4): structured templates with a not-legal-advice disclaimer.
    nda = "nda"
    contractor_agreement = "contractor_agreement"
    founder_agreement = "founder_agreement"
    safe = "safe"
    custom = "custom"
    # Legal slice 3 templates. The column is a 20 character non-native enum: no migration.
    employment_offer = "employment_offer"
    convertible_note = "convertible_note"
    ip_assignment = "ip_assignment"
    services_agreement = "services_agreement"


class DocumentStatus(enum.StrEnum):
    draft = "draft"
    final = "final"


class ShareAccess(enum.StrEnum):
    view = "view"
    comment = "comment"


class ScanStatus(enum.StrEnum):
    """Malware-scan state of an uploaded Documents file; only `clean` may be signed or shared."""

    pending = "pending"
    clean = "clean"
    blocked = "blocked"


class SignatureRequestStatus(enum.StrEnum):
    awaiting = "awaiting"
    complete = "complete"
    cancelled = "cancelled"


class CourseLevel(enum.StrEnum):
    beginner = "beginner"
    intermediate = "intermediate"
    advanced = "advanced"


class ReviewStatus(enum.StrEnum):
    """Editorial state of Academy content: everything starts as a draft until it is reviewed."""

    draft = "draft"
    reviewed = "reviewed"


class BusinessPlanStatus(enum.StrEnum):
    generating = "generating"
    complete = "complete"
    failed = "failed"


class BriefingStatus(enum.StrEnum):
    generating = "generating"
    ready = "ready"
    failed = "failed"


class ChatMessageRole(enum.StrEnum):
    user = "user"
    assistant = "assistant"


class ChatMessageStatus(enum.StrEnum):
    # user turns are `ready` immediately; an assistant turn starts `generating`
    # (Pattern B: the POST enqueues ai.cofounder.reply; the FE polls) and ends
    # `ready` or `failed` (LLM error / over budget).
    generating = "generating"
    ready = "ready"
    failed = "failed"
    # The founder pressed Cancel while the reply was generating (D-AI-2). Terminal; the content
    # stays empty and the conversation accepts a new message.
    cancelled = "cancelled"


class EnrichmentStatus(enum.StrEnum):
    generating = "generating"
    ready = "ready"


class ContentStatus(enum.StrEnum):
    draft = "draft"
    scheduled = "scheduled"
    published = "published"


class ChannelStatus(enum.StrEnum):
    active = "active"
    testing = "testing"
    paused = "paused"
    not_started = "not_started"


class ChannelKey(enum.StrEnum):
    organic_social = "organic_social"
    paid_social = "paid_social"
    search = "search"
    email = "email"
    content_seo = "content_seo"
    partnerships = "partnerships"
    events = "events"
    referral = "referral"


class CampaignObjective(enum.StrEnum):
    awareness = "awareness"
    leads = "leads"
    sales = "sales"
    launch = "launch"


class CampaignStatus(enum.StrEnum):
    draft = "draft"
    active = "active"
    paused = "paused"
    completed = "completed"


class CopyPlatform(enum.StrEnum):
    """Where a piece of copy will run; picks the length limit (see services/marketing/platforms)."""

    x = "x"
    instagram = "instagram"
    linkedin = "linkedin"
    facebook = "facebook"
    whatsapp = "whatsapp"
    google_ads_headline = "google_ads_headline"
    google_ads_description = "google_ads_description"
    email_subject = "email_subject"


class FitLevel(enum.StrEnum):
    high = "high"
    medium = "medium"
    low = "low"


class MarketingGenerationKind(enum.StrEnum):
    copy = "copy"
    plan_week = "plan_week"
    channel_plan = "channel_plan"
    channel_fit = "channel_fit"
    content_gap = "content_gap"


class MarketingGenerationStatus(enum.StrEnum):
    generating = "generating"
    ready = "ready"
    failed = "failed"


class AssetType(enum.StrEnum):
    ad = "ad"
    social_post = "social_post"
    email = "email"
    landing_headline = "landing_headline"
    product_description = "product_description"


class CopyTone(enum.StrEnum):
    bold = "bold"
    friendly = "friendly"
    expert = "expert"
    playful = "playful"


class RiskLevel(enum.StrEnum):
    low = "low"
    medium = "medium"
    high = "high"


class AssumptionStatus(enum.StrEnum):
    untested = "untested"
    testing = "testing"
    validated = "validated"
    invalidated = "invalidated"


class ExperimentType(enum.StrEnum):
    smoke_test = "smoke_test"
    landing_page = "landing_page"
    ad_test = "ad_test"
    other = "other"


class ExperimentStatus(enum.StrEnum):
    draft = "draft"
    live = "live"
    ended = "ended"


class InterviewVerdict(enum.StrEnum):
    supports = "supports"
    contradicts = "contradicts"
    neutral = "neutral"


class SurveyStatus(enum.StrEnum):
    draft = "draft"
    open = "open"
    closed = "closed"


class MarketingMetricName(enum.StrEnum):
    visits = "visits"
    impressions = "impressions"
    clicks = "clicks"
    conversions = "conversions"
    spend = "spend"


class TransactionDirection(enum.StrEnum):
    inflow = "in"
    outflow = "out"


class TransactionSource(enum.StrEnum):
    manual = "manual"
    bank = "bank"
    accounting = "accounting"
    paystack = "paystack"
    flutterwave = "flutterwave"
    invoice = "invoice"
    expense = "expense"
    # An uploaded statement (finance spreadsheet import, D-FIN-IMP-9). 11 chars: fits length=12.
    spreadsheet = "spreadsheet"


class ConnectionStatus(enum.StrEnum):
    active = "active"
    needs_attention = "needs_attention"
    disconnected = "disconnected"


class PaymentProvider(enum.StrEnum):
    paystack = "paystack"
    flutterwave = "flutterwave"


class InvoiceStatus(enum.StrEnum):
    draft = "draft"
    sent = "sent"
    paid = "paid"


class InvoiceTerms(enum.StrEnum):
    net_15 = "net_15"
    net_30 = "net_30"
    due_on_receipt = "due_on_receipt"


class FinancialModelStatus(enum.StrEnum):
    generating = "generating"
    complete = "complete"
    failed = "failed"


class CalendarEventType(enum.StrEnum):
    milestone = "milestone"
    meeting = "meeting"
    deadline = "deadline"
    task = "task"


class LeadSource(enum.StrEnum):
    manual = "manual"
    csv = "csv"
    referral = "referral"
    inbound = "inbound"
    event = "event"
    other = "other"


class LeadStatus(enum.StrEnum):
    new = "new"
    working = "working"
    qualified = "qualified"
    disqualified = "disqualified"
    converted = "converted"


class StageKind(enum.StrEnum):
    open = "open"
    won = "won"
    lost = "lost"


class ActivityKind(enum.StrEnum):
    call = "call"
    email = "email"
    meeting = "meeting"
    note = "note"


class ClosedReason(enum.StrEnum):
    price = "price"
    timing = "timing"
    competitor = "competitor"
    no_budget = "no_budget"
    ghosted = "ghosted"
    other = "other"


class CoachDifficulty(enum.StrEnum):
    friendly = "friendly"
    neutral = "neutral"
    tough = "tough"


class CoachSessionStatus(enum.StrEnum):
    # `scoring` while the scorecard job runs; `ended` once it finished (scorecard present) or
    # failed (scorecard null + scorecard_error set; ending again retries).
    active = "active"
    scoring = "scoring"
    ended = "ended"


class CallPrepStatus(enum.StrEnum):
    generating = "generating"
    ready = "ready"
    failed = "failed"


class SequenceStatus(enum.StrEnum):
    active = "active"
    paused = "paused"
    archived = "archived"


class EnrollmentStatus(enum.StrEnum):
    active = "active"
    completed = "completed"
    replied = "replied"
    unsubscribed = "unsubscribed"
    bounced = "bounced"
    stopped = "stopped"


class SendStatus(enum.StrEnum):
    # `pending` is a reservation made BEFORE the SMTP call (at-most-once); `unknown` is a
    # reservation that was never confirmed (the worker died mid-send): never resent.
    pending = "pending"
    sent = "sent"
    failed = "failed"
    bounced = "bounced"
    unknown = "unknown"


class SendKind(enum.StrEnum):
    sequence = "sequence"
    follow_up = "follow_up"


class SuppressionReason(enum.StrEnum):
    unsubscribed = "unsubscribed"
    bounced = "bounced"
    complained = "complained"


class DraftKind(enum.StrEnum):
    sequence_step = "sequence_step"
    follow_up = "follow_up"


class DraftStatus(enum.StrEnum):
    generating = "generating"
    ready = "ready"
    failed = "failed"


class StaffRole(enum.StrEnum):
    admin = "admin"
    super_admin = "super_admin"


class FlagStage(enum.StrEnum):
    """A product label shown on the flag card. It does not change who gets the feature."""

    beta = "beta"
    ga = "ga"
    internal = "internal"


class ApprovalAction(enum.StrEnum):
    """What a Super Admin may ask a second Super Admin to approve (Admin slice E)."""

    maintenance_enable = "maintenance_enable"
    global_signout = "global_signout"


class ApprovalStatus(enum.StrEnum):
    pending = "pending"
    approved = "approved"
    rejected = "rejected"
    expired = "expired"
    cancelled = "cancelled"


class TicketStatus(enum.StrEnum):
    open = "open"
    resolved = "resolved"


class TicketPriority(enum.StrEnum):
    """P1 is the most urgent. Founders never set it; it defaults from the category."""

    p1 = "P1"
    p2 = "P2"
    p3 = "P3"
    p4 = "P4"


class TicketCategory(enum.StrEnum):
    billing = "billing"
    account = "account"
    bug = "bug"
    how_to = "how_to"
    feature_request = "feature_request"
    other = "other"


class ReportItemType(enum.StrEnum):
    """What a founder can report."""

    ai_message = "ai_message"
    comment = "comment"
    # Marketplace (slice B). Reviews join in slice F.
    listing = "listing"
    provider = "provider"


class ReportReason(enum.StrEnum):
    spam = "spam"
    abusive = "abusive"
    harmful = "harmful"
    inaccurate = "inaccurate"
    privacy = "privacy"
    other = "other"


class ReportStatus(enum.StrEnum):
    open = "open"
    escalated = "escalated"
    dismissed = "dismissed"
    removed = "removed"
    restored = "restored"


class FundingRoundStatus(enum.StrEnum):
    planning = "planning"
    open = "open"
    closed = "closed"


class FundingCurrency(enum.StrEnum):
    """D-FUND-7: one currency per round, no conversion."""

    NGN = "NGN"
    USD = "USD"


class InvestorType(enum.StrEnum):
    angel = "angel"
    vc = "vc"
    syndicate = "syndicate"
    other = "other"


class InvestorStage(enum.StrEnum):
    """The PRD's seven fixed stages (D-FUND-L8), in board order."""

    research = "research"
    outreach = "outreach"
    meeting = "meeting"
    diligence = "diligence"
    term_sheet = "term_sheet"
    committed = "committed"
    passed = "passed"


class PassedReason(enum.StrEnum):
    valuation = "valuation"
    stage_mismatch = "stage_mismatch"
    sector_conflict = "sector_conflict"
    ghosted = "ghosted"
    other = "other"


class InvestorEventKind(enum.StrEnum):
    stage_change = "stage_change"
    note = "note"
    email = "email"
    call = "call"
    meeting = "meeting"


class ProviderStatus(enum.StrEnum):
    """Where a Marketplace expert is in vetting (design §2). Only `approved` is ever visible to
    founders. `invited` and `applied` are drafts the expert is still filling in."""

    invited = "invited"
    applied = "applied"
    in_review = "in_review"
    changes_requested = "changes_requested"
    approved = "approved"
    suspended = "suspended"
    rejected = "rejected"


class MarketplaceFilePurpose(enum.StrEnum):
    credential = "credential"
    portfolio = "portfolio"
    avatar = "avatar"
    brief = "brief"
    delivery = "delivery"
    message = "message"


class ListingType(enum.StrEnum):
    consultation = "consultation"
    package = "package"


class ListingStatus(enum.StrEnum):
    """`pending_review` is a first submission; a live listing's edit to a reviewed field keeps the
    listing `active` and parks the edit in `pending_revision_json` (D-MP-L8)."""

    draft = "draft"
    pending_review = "pending_review"
    active = "active"
    paused = "paused"
    unlisted = "unlisted"
    rejected = "rejected"


class AvailabilityKind(enum.StrEnum):
    blocked = "blocked"
    extra = "extra"


class IpAssetType(enum.StrEnum):
    trademark = "trademark"
    patent = "patent"
    copyright = "copyright"
    domain = "domain"


class IpAssetStatus(enum.StrEnum):
    # Three values, not four. The FE table displays "Expired", but its add drawer cannot create
    # it: expiry is a consequence of renewal_on passing, so it is derived, never stored (D9).
    drafting = "drafting"
    filed = "filed"
    registered = "registered"


class ComplianceStatus(enum.StrEnum):
    # Stored. `upcoming`, `due_soon` and `overdue` are derived from due_on against today (D12).
    open = "open"
    done = "done"


class Recurrence(enum.StrEnum):
    none = "none"
    monthly = "monthly"
    quarterly = "quarterly"
    annually = "annually"


class AdvisorRequestStatus(enum.StrEnum):
    """PRD 13.6's three statuses plus `cancelled` (D-LEG-14; there is deliberately no reopen).

    `in_review` is set by the advisor's FIRST COMMENT (D-LEG-17), never by merely opening the
    request: a stray click must not tell the founder their lawyer is working on it.
    """

    requested = "requested"
    in_review = "in_review"
    returned = "returned"
    cancelled = "cancelled"


# Marketplace (slice C): only a founder books and pays (D-MP-L1); founder and team member read.
MARKETPLACE_WRITE_ROLES: frozenset[MembershipRole] = frozenset({MembershipRole.founder})


class BookingStatus(enum.StrEnum):
    """Design §5 state machine. Slice C moves a booking through `pending_payment`,
    `awaiting_provider`, `confirmed` / `in_progress` and the closed states `declined`, `expired`,
    `cancelled`; delivery, disputes and completion arrive in slices D and E."""

    pending_payment = "pending_payment"
    awaiting_provider = "awaiting_provider"
    confirmed = "confirmed"
    in_progress = "in_progress"
    delivered = "delivered"
    disputed = "disputed"
    completed = "completed"
    refunded = "refunded"
    partially_refunded = "partially_refunded"
    cancelled = "cancelled"
    declined = "declined"
    expired = "expired"


class OrderStatus(enum.StrEnum):
    pending = "pending"
    paid = "paid"
    held = "held"
    released = "released"
    refunded = "refunded"
    partially_refunded = "partially_refunded"
    failed = "failed"


class LedgerKind(enum.StrEnum):
    charge = "charge"
    release = "release"
    commission = "commission"
    refund = "refund"
    payout = "payout"
    payout_reversal = "payout_reversal"
    chargeback = "chargeback"
    adjustment = "adjustment"


class ToolCategory(enum.StrEnum):
    """The Tools directory's fixed categories (design 2026-12-18 §3), so the filter stays tidy."""

    accounting_finance = "accounting_finance"
    payments = "payments"
    banking = "banking"
    code_development = "code_development"
    design = "design"
    marketing = "marketing"
    sales_crm = "sales_crm"
    customer_support = "customer_support"
    meetings_notes = "meetings_notes"
    productivity = "productivity"
    legal_compliance = "legal_compliance"
    hr_payroll = "hr_payroll"
    hosting_cloud = "hosting_cloud"
    ai = "ai"


class ToolPrice(enum.StrEnum):
    free = "free"
    free_plan = "free_plan"
    paid = "paid"


class ToolClickKind(enum.StrEnum):
    visit = "visit"
    connect = "connect"
