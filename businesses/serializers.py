from rest_framework import serializers

from .models import BusinessProfile, BusinessDocument,BusinessNDA
from accounts.models import FinanceType
from accounts.models import CustomUser
from .models import ProjectFundingInterest,FundingAgreement
from .models import FundingOffer
from django.utils import timezone
from django.urls import reverse


class BusinessListSerializer(serializers.ModelSerializer):
    email = serializers.EmailField(
        source="user.email",
        read_only=True
    )

    joined = serializers.DateTimeField(
        source="user.created_at",
        read_only=True
    )

    class Meta:
        model = BusinessProfile
        fields = [
            "id",
            "full_name",
            "business_trade_name",
            "sector",
            "email",
            "status",
            "joined",
        ]

class BusinessCreateSerializer(serializers.Serializer):
    
    full_name = serializers.CharField(
        max_length=255
    )

    business_trade_name = serializers.CharField(
        max_length=255
    )

    cin_reg_no = serializers.CharField(
        max_length=100,
        required=False,
        allow_blank=True
    )

    business_type = serializers.ChoiceField(
        choices=BusinessProfile.BUSINESS_TYPE_CHOICES
    )

    sector = serializers.ChoiceField(
        choices=BusinessProfile.SECTOR_CHOICES,
        required=False,
        allow_blank=True
    )

    city_hq = serializers.CharField(
        max_length=100,
        required=False,
        allow_blank=True
    )

    email = serializers.EmailField()

    mobile_number = serializers.CharField(
        max_length=20,
        required=False,
        allow_blank=True
    )

    status = serializers.ChoiceField(
        choices=BusinessProfile.STATUS_CHOICES,
        default="active"
    )

    business_incorporation_date = serializers.DateField()

    finance_type = serializers.PrimaryKeyRelatedField(
        queryset=FinanceType.objects.all(),
        many=True,
        allow_empty=False
    )

    finance_amount = serializers.DecimalField(
        max_digits=15,
        decimal_places=2
    )

    customers = serializers.CharField()

    funding_purpose = serializers.CharField(
        max_length=255
    )

    preferred_funding_term = serializers.CharField(
        max_length=100
    )

class BusinessDetailSerializer(serializers.ModelSerializer):
    email = serializers.EmailField(
        source="user.email",
        read_only=True
    )

    joined = serializers.DateTimeField(
        source="user.created_at",
        read_only=True
    )

    finance_type = serializers.SerializerMethodField()

    class Meta:
        model = BusinessProfile
        fields = [
            "id",
            "full_name",
            "business_trade_name",
            "cin_reg_no",
            "business_type",
            "sector",
            "city_hq",
            "email",
            "mobile_number",
            "status",
            "business_incorporation_date",
            "finance_type",
            "finance_amount",
            "customers",
            "funding_purpose",
            "preferred_funding_term",
            "joined",
        ]

    def get_finance_type(self, obj):
        return [
            {
                "id": finance.id,
                "name": finance.name
            }
            for finance in obj.finance_type.all()
        ]


class BusinessUpdateSerializer(serializers.Serializer):

    full_name = serializers.CharField(
        max_length=255
    )

    business_trade_name = serializers.CharField(
        max_length=255
    )

    cin_reg_no = serializers.CharField(
        max_length=100,
        required=False,
        allow_blank=True,
        allow_null=True
    )

    business_type = serializers.ChoiceField(
        choices=BusinessProfile.BUSINESS_TYPE_CHOICES
    )

    sector = serializers.ChoiceField(
        choices=BusinessProfile.SECTOR_CHOICES,
        required=False,
        allow_blank=True,
        allow_null=True
    )

    city_hq = serializers.CharField(
        max_length=100,
        required=False,
        allow_blank=True,
        allow_null=True
    )

    email = serializers.EmailField()

    mobile_number = serializers.CharField(
        max_length=20,
        required=False,
        allow_blank=True,
        allow_null=True
    )

    status = serializers.ChoiceField(
        choices=BusinessProfile.STATUS_CHOICES
    )

    def validate_email(self, value):
        return value.lower()

    def validate(self, data):

        email = data["email"]

        if CustomUser.objects.filter(
            email__iexact=email
        ).exclude(
            pk=self.instance.user.pk
        ).exists():
            raise serializers.ValidationError({
                "email": "An account with this email already exists."
            })

        return data

    def update(self, instance, validated_data):

        user = instance.user

        user.email = validated_data["email"]
        user.username = validated_data["email"]

        user.save(
            update_fields=["email", "username"]
        )

        instance.full_name = validated_data["full_name"]
        instance.business_trade_name = validated_data["business_trade_name"]
        instance.cin_reg_no = validated_data.get(
            "cin_reg_no"
        )
        instance.business_type = validated_data["business_type"]
        instance.sector = validated_data.get(
            "sector"
        )
        instance.city_hq = validated_data.get(
            "city_hq"
        )
        instance.mobile_number = validated_data.get(
            "mobile_number"
        )
        instance.status = validated_data["status"]

        instance.save()

        return instance



class BusinessDocumentSerializer(serializers.ModelSerializer):
    
    file = serializers.FileField(use_url=False)

    file_url = serializers.SerializerMethodField()

    uploaded_by_email = serializers.EmailField(
        source="uploaded_by.email",
        read_only=True,
    )

    reviewed_by_email = serializers.EmailField(
        source="reviewed_by.email",
        read_only=True,
    )

    class Meta:
        model = BusinessDocument

        fields = [
            "id",
            "business",
            "document_type",
            "document_name",
            "file",
            "file_url",
            "status",
            "admin_note",
            "uploaded_by",
            "uploaded_by_email",
            "uploaded_at",
            "reviewed_by",
            "reviewed_by_email",
            "reviewed_at",
            "created_at",
            "updated_at",
        ]

        read_only_fields = [
            "business",
            "status",
            "admin_note",
            "uploaded_by",
            "uploaded_at",
            "reviewed_by",
            "reviewed_at",
            "created_at",
            "updated_at",
        ]

    def get_file_url(self, obj):

        if not obj.file:
            return None

        url = reverse(
            "business-document-download",
            kwargs={"document_id": obj.id},
        )

        request = self.context.get("request")

        if request:
            return request.build_absolute_uri(url)

        return url

    def to_representation(self, instance):

        data = super().to_representation(instance)

        data["file"] = data["file_url"]

        return data




class BusinessVerificationSerializer(serializers.ModelSerializer):
    verified_by_email = serializers.EmailField(
        source="verified_by.email",
        read_only=True,
        allow_null=True,
    )

    class Meta:
        model = BusinessProfile
        fields = [
            "id",
            "business_trade_name",
            "verification_status",
            "verification_note",
            "verified_at",
            "verified_by",
            "verified_by_email",
        ]
        read_only_fields = [
            "id",
            "business_trade_name",
            "verified_at",
            "verified_by",
            "verified_by_email",
        ]


class MyBusinessProfileSerializer(serializers.ModelSerializer):
    email_address = serializers.EmailField(
        source="user.email",
        read_only=True,
    )

    business_type_display = serializers.CharField(
        source="get_business_type_display",
        read_only=True,
    )

    sector_display = serializers.CharField(
        source="get_sector_display",
        read_only=True,
    )

    class Meta:
        model = BusinessProfile
        fields = [
            "id",
            "full_name",
            "business_trade_name",
            "cin_reg_no",
            "business_type",
            "business_type_display",
            "sector",
            "sector_display",
            "city_hq",
            "email_address",
            "mobile_number",
            "status",
            "verification_status",
        ]
        read_only_fields = [
            "id",
            "full_name",
            "status",
            "verification_status",
        ]


from rest_framework import serializers




from rest_framework import serializers


# 1. Display NDA details

class BusinessNDASerializer(serializers.ModelSerializer):
    
    business_name = serializers.CharField(
        source="business.business_trade_name",
        read_only=True,
    )

    nda_document = serializers.SerializerMethodField()

    signed_document = serializers.SerializerMethodField()

    class Meta:
        model = BusinessNDA

        fields = [
            "id",
            "business",
            "business_name",
            "status",
            "nda_document",
            "signed_document",
            "sent_at",
            "signed_at",
            "executed_on",
            "verified_at",
            "verified_by",
            "admin_note",
            "created_at",
            "updated_at",
        ]

        read_only_fields = fields

    def get_nda_document(self, obj):

        if not obj.nda_document:
            return None

        url = reverse(
            "business-nda-download",
            kwargs={
                "business_id": obj.business_id,
                "document_type": "original",
            },
        )

        request = self.context.get("request")

        if request:
            return request.build_absolute_uri(url)

        return url

    def get_signed_document(self, obj):

        if not obj.signed_document:
            return None

        url = reverse(
            "business-nda-download",
            kwargs={
                "business_id": obj.business_id,
                "document_type": "signed",
            },
        )

        request = self.context.get("request")

        if request:
            return request.build_absolute_uri(url)

        return url


# 2. Admin uploads NDA document

class BusinessNDAUploadSerializer(serializers.Serializer):

    nda_document = serializers.FileField()

    def validate_nda_document(self, value):

        if not value.name.lower().endswith(".pdf"):
            raise serializers.ValidationError(
                "Only PDF documents are allowed."
            )

        if value.size > 10 * 1024 * 1024:
            raise serializers.ValidationError(
                "Maximum allowed file size is 10 MB."
            )

        return value


# 3. Business uploads signed NDA

class BusinessNDASignedSerializer(serializers.Serializer):

    signed_document = serializers.FileField()

    def validate_signed_document(self, value):

        if not value.name.lower().endswith(".pdf"):
            raise serializers.ValidationError(
                "Only PDF documents are allowed."
            )

        if value.size > 10 * 1024 * 1024:
            raise serializers.ValidationError(
                "Maximum allowed file size is 10 MB."
            )

        return value


# 4. Admin verifies signed NDA

class BusinessNDAReviewSerializer(serializers.Serializer):

    status = serializers.ChoiceField(
        choices=["verified", "rejected"]
    )

    executed_on = serializers.DateField(
        required=False,
        allow_null=True
    )

    admin_note = serializers.CharField(
        required=False,
        allow_blank=True
    )

    def validate(self, attrs):

        if attrs["status"] == "verified":
            if not attrs.get("executed_on"):
                raise serializers.ValidationError({
                    "executed_on": (
                        "NDA execution date is required."
                    )
                })

        if attrs["status"] == "rejected":
            if not attrs.get("admin_note", "").strip():
                raise serializers.ValidationError({
                    "admin_note": (
                        "Rejection reason is required."
                    )
                })

        return attrs



class BusinessProfileConfirmationSerializer(
    serializers.ModelSerializer
):

    class Meta:
        model = BusinessProfile

        fields = [
            "full_name",
            "business_trade_name",
            "cin_reg_no",
            "business_type",
            "sector",
            "city_hq",
            "mobile_number",
            "business_incorporation_date",
        ]

        extra_kwargs = {
            "full_name": {"required": True, "allow_blank": False},
            "business_trade_name": {
                "required": True,
                "allow_blank": False
            },
            "cin_reg_no": {
                "required": True,
                "allow_blank": False,
                "allow_null": False
            },
            "business_type": {"required": True},
            "sector": {
                "required": True,
                "allow_blank": False,
                "allow_null": False
            },
            "city_hq": {
                "required": True,
                "allow_blank": False,
                "allow_null": False
            },
            "mobile_number": {
                "required": True,
                "allow_blank": False,
                "allow_null": False
            },
            "business_incorporation_date": {
                "required": True,
                "allow_null": False
            },
        }

    def validate(self, attrs):
        for field in [
            "full_name",
            "business_trade_name",
            "cin_reg_no",
            "city_hq",
            "mobile_number",
        ]:
            if not str(attrs.get(field, "")).strip():
                raise serializers.ValidationError({
                    field: "This field is required."
                })

        return attrs



class AdminFundingInterestSerializer(serializers.ModelSerializer):

    project_name = serializers.CharField(
        source="project.project_name",
        read_only=True
    )

    project_reference = serializers.CharField(
        source="project.reference_no",
        read_only=True
    )

    business_id = serializers.IntegerField(
        source="project.business_id",
        read_only=True
    )

    business_name = serializers.CharField(
        source="project.business.business_trade_name",
        read_only=True
    )

    investor_email = serializers.EmailField(
        source="funding_partner.email",
        read_only=True
    )

    status_display = serializers.CharField(
        source="get_status_display",
        read_only=True
    )

    class Meta:
        model = ProjectFundingInterest

        fields = [
            "id",
            "project",
            "project_name",
            "project_reference",
            "business_id",
            "business_name",
            "funding_partner",
            "investor_email",
            "proposed_amount",
            "status",
            "status_display",
            "notes",
            "admin_note",
            "reviewed_by",
            "reviewed_at",
            "created_at",
            "updated_at",
        ]

        read_only_fields = fields




class FundingOfferSerializer(serializers.ModelSerializer):

    interest_id = serializers.IntegerField(
        read_only=True
    )

    project_id = serializers.IntegerField(
        source="interest.project_id",
        read_only=True,
    )

    project_name = serializers.CharField(
        source="interest.project.project_name",
        read_only=True,
    )

    status = serializers.CharField(
        source="interest.status",
        read_only=True,
    )

    is_expired = serializers.SerializerMethodField()
    can_respond = serializers.SerializerMethodField()
    agreement_id = serializers.SerializerMethodField()
    agreement_status = serializers.SerializerMethodField()

    def get_agreement_id(self, obj):
        agreement = getattr(obj, "agreement", None)
        return agreement.id if agreement else None


    def get_agreement_status(self, obj):
        agreement = getattr(obj, "agreement", None)
        return agreement.status if agreement else None


    class Meta:
        model = FundingOffer

        fields = [
            "id",
            "interest_id",
            "project_id",
            "project_name",
            "amount",
            "currency",
            "financing_type",
            "tenure_months",
            "annual_rate",
            "equity_percentage",
            "repayment_frequency",
            "valid_until",
            "terms_and_conditions",
            "status",
            "is_expired",
            "created_at",
            "updated_at",
            "business_response_note",
            "business_responded_at",
            "business_responded_by",
            "can_respond",
            "agreement_id",
            "agreement_status",
        ]

        read_only_fields = [
            "id",
            "interest_id",
            "project_id",
            "project_name",
            "status",
            "is_expired",
            "created_at",
            "updated_at",
            "business_response_note",
            "business_responded_at",
            "business_responded_by",
            "can_respond",
        ]

    def get_is_expired(self, obj):
        return obj.valid_until < timezone.localdate()

    def get_can_respond(self, obj):
        return (
        obj.interest.status == "offer_sent"
        and obj.valid_until >= timezone.localdate()
    )

    def validate(self, attrs):

        errors = {}

        financing_type = attrs.get("financing_type")
        tenure = attrs.get("tenure_months")
        annual_rate = attrs.get("annual_rate")
        equity = attrs.get("equity_percentage")
        repayment = attrs.get("repayment_frequency")
        valid_until = attrs.get("valid_until")
        terms = attrs.get("terms_and_conditions", "")

        if valid_until and valid_until <= timezone.localdate():
            errors["valid_until"] = (
                "Offer expiry must be a future date."
            )

        if not terms.strip():
            errors["terms_and_conditions"] = (
                "Financing terms are required."
            )

        if financing_type in ["debt", "islamic"]:

            if not tenure:
                errors["tenure_months"] = (
                    "Financing tenure is required."
                )

            if annual_rate is None:
                errors["annual_rate"] = (
                    "Annual interest or profit rate is required."
                )

            if not repayment:
                errors["repayment_frequency"] = (
                    "Repayment frequency is required."
                )

            if equity is not None:
                errors["equity_percentage"] = (
                    "Not applicable to this financing type."
                )

        elif financing_type == "equity":

            if equity is None:
                errors["equity_percentage"] = (
                    "Equity percentage is required."
                )

            if tenure is not None:
                errors["tenure_months"] = (
                    "Not applicable to equity financing."
                )

            if annual_rate is not None:
                errors["annual_rate"] = (
                    "Not applicable to equity financing."
                )

            if repayment:
                errors["repayment_frequency"] = (
                    "Not applicable to equity financing."
                )

        if errors:
            raise serializers.ValidationError(errors)

        return attrs


class FundingAgreementSerializer(serializers.ModelSerializer):

    status_display = serializers.CharField(
        source="get_status_display",
        read_only=True,
    )

    interest_id = serializers.IntegerField(
        source="funding_offer.interest_id",
        read_only=True,
    )

    original_uploaded = serializers.SerializerMethodField()
    investor_signed = serializers.SerializerMethodField()
    business_signed = serializers.SerializerMethodField()

    class Meta:
        model = FundingAgreement

        fields = [
            "id",
            "agreement_number",
            "funding_offer",
            "interest_id",
            "status",
            "status_display",
            "original_uploaded",
            "investor_signed",
            "business_signed",
            "uploaded_by",
            "investor_signed_by",
            "investor_signed_at",
            "business_signed_by",
            "business_signed_at",
            "verified_by",
            "verified_at",
            "executed_on",
            "admin_note",
            "created_at",
            "updated_at",
        ]

        read_only_fields = fields

    def get_original_uploaded(self, obj):
        return bool(obj.agreement_document)

    def get_investor_signed(self, obj):
        return bool(obj.investor_signed_document)

    def get_business_signed(self, obj):
        return bool(obj.business_signed_document)
