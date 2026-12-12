from django.db import transaction
from django.contrib.auth.tokens import default_token_generator
from django.utils.http import urlsafe_base64_encode
from django.utils.encoding import force_bytes
from django.core.mail import send_mail
from django.utils import timezone

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAdminUser,IsAuthenticated
from projects.models import Project, ProjectDocument,ProjectStageHistory
from projects.serializers import AdminProjectListSerializer,ProjectDocumentSerializer

from accounts.models import CustomUser
from django.shortcuts import get_object_or_404
from BusinessFinancing.document_downloads import download_document
from .models import PartnerProfile,PartnerKYCDocument
from .serializers import (
    PartnerListSerializer,
    PartnerCreateSerializer,
    PartnerDetailSerializer,
    PartnerUpdateSerializer,
    ConsultingPartnerProfileSerializer,
    PartnerKYCDocumentSerializer
)
from notifications.services import (
    create_notification,
    notify_admins
)


class PartnerListView(APIView):
    permission_classes = [IsAdminUser]

    def get(self, request):
        partners = (
            PartnerProfile.objects
            .select_related("user")
            .all()
            .order_by("-created_at")
        )

        serializer = PartnerListSerializer(
            partners,
            many=True
        )

        return Response(
            serializer.data,
            status=status.HTTP_200_OK
        )


class PartnerCreateView(APIView):
    permission_classes = [IsAdminUser]

    @transaction.atomic
    def post(self, request):
        serializer = PartnerCreateSerializer(data=request.data)

        if not serializer.is_valid():
            return Response(
                serializer.errors,
                status=status.HTTP_400_BAD_REQUEST
            )

        data = serializer.validated_data

        # Create an account with a usable, securely hashed password.
        email = data["email"]

        user = CustomUser.objects.create_user(
            username=email,
            email=email,
            password=data["password"],
            user_type="consulting_partner"
        )

        # Create the partner profile.
        partner = PartnerProfile.objects.create(
            user=user,
            full_name=data["full_name"],
            organization_name=data["organization_name"],
            specialty=data["specialty"],
            phone=data.get("phone", ""),
            status=data["status"]
        )

        return Response(
            {
                "message": "Funding Partner created successfully.",
                "partner": {
                    "id": partner.id,
                    "full_name": partner.full_name,
                    "organization_name": partner.organization_name,
                    "specialty": partner.specialty,
                    "email": user.email,
                    "phone": partner.phone,
                    "status": partner.status
                }
            },
            status=status.HTTP_201_CREATED
        )


class PartnerDetailView(APIView):
    permission_classes = [IsAdminUser]

    def get(Self, request, pk):
        try:
            partner = (
                PartnerProfile.objects.select_related("user").get(pk=pk)
            )
        except PartnerProfile.DoesNotExist:
            return Response(
                {"detail": "Funding Partner not found."},
                status=status.HTTP_404_NOT_FOUND
            )

        serializer = PartnerDetailSerializer(partner)

        return Response(
            serializer.data,
            status=status.HTTP_200_OK
        )
        
class PartnerDeactivateView(APIView):
    permission_classes = [IsAdminUser]

    @transaction.atomic
    def patch(self, request, pk):
        try:
            partner = (
                PartnerProfile.objects
                .select_related("user")
                .get(pk=pk)
            )
        except PartnerProfile.DoesNotExist:
            return Response(
                {"detail": "Funding Partner not found."},
                status=status.HTTP_404_NOT_FOUND
            )

        if partner.status == "inactive":
            return Response(
                {"detail": "Funding Partner is already inactive."},
                status=status.HTTP_400_BAD_REQUEST
            )

        partner.status = "inactive"
        partner.save(update_fields=["status"])

        user = partner.user
        user.is_active = False
        user.save(update_fields=["is_active"])

        return Response(
            {
                "message": "Funding Partner deactivated successfully.",
                "partner": {
                    "id": partner.id,
                    "organization_name": partner.organization_name,
                    "status": partner.status,
                    "is_active": user.is_active,
                },
            },
            status=status.HTTP_200_OK
        )
    
class PartnerActivateView(APIView):
    permission_classes = [IsAdminUser]

    @transaction.atomic
    def patch(self, request, pk):
        try:
            partner = (
                PartnerProfile.objects
                .select_related("user")
                .get(pk=pk)
            )
        except PartnerProfile.DoesNotExist:
            return Response(
                {"detail": "Funding Partner not found."},
                status=status.HTTP_404_NOT_FOUND
            )

        if partner.status != "inactive":
            return Response(
                {"detail": "Funding Partner is already active."},
                status=status.HTTP_400_BAD_REQUEST
            )

        partner.status = "active"
        partner.save(update_fields=["status"])

        user = partner.user
        user.is_active = True
        user.save(update_fields=["is_active"])

        return Response(
            {
                "message": "Funding Partner activated successfully.",
                "partner": {
                    "id": partner.id,
                    "organization_name": partner.organization_name,
                    "status": partner.status,
                    "is_active": user.is_active,
                },
            },
            status=status.HTTP_200_OK
        )





class ConsultingPartnerDashboardView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        # Only Consulting Partners can access this dashboard.
        if request.user.user_type != "consulting_partner":
            return Response(
                {
                    "detail": (
                        "Only consulting partners can "
                        "access this dashboard."
                    )
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        # Get the logged-in user's partner profile.
        try:
            partner = request.user.partner_profile
        except PartnerProfile.DoesNotExist:
            return Response(
                {"detail": "Consulting Partner profile not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        # Projects assigned to this partner only.
        assigned_projects = Project.objects.filter(
            assigned_partner=partner
        )

        # Documents belonging to assigned projects.
        documents = ProjectDocument.objects.filter(
            project__assigned_partner=partner
        )

        # Total projects assigned to this partner.
        assigned_count = assigned_projects.count()

        # Documents waiting for the consultant's review.
        pending_reviews = documents.filter(
            status__in=["uploaded", "under_review"]
        ).count()

        # Projects finalized by Admin.
        completed_reviews = assigned_projects.filter(
            stage__in=["approved", "rejected"],
            partner_review_result__isnull=False,
            admin_final_reviewed_at__isnull=False,
        ).count()

        return Response(
            {
                "success": True,
                "message": (
                    "Consulting Partner dashboard "
                    "loaded successfully."
                ),
                "data": {
                    "summary": {
                        "assigned_projects": assigned_count,
                        "pending_reviews": pending_reviews,
                        "completed_reviews": completed_reviews,
                    }
                },
            },
            status=status.HTTP_200_OK,
        )



class PartnerAssignedProjectsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        # Only Consulting Partners can access this endpoint.
        if request.user.user_type != "consulting_partner":
            return Response(
                {
                    "detail": (
                        "Only consulting partners can "
                        "access these projects."
                    )
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        try:
            partner = request.user.partner_profile
        except PartnerProfile.DoesNotExist:
            return Response(
                {
                    "detail": (
                        "Consulting Partner profile not found."
                    )
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        projects = (
            Project.objects
            .filter(assigned_partner=partner)
            .select_related("business", "assigned_partner")
            .order_by("-created_at")
        )

        serializer = AdminProjectListSerializer(
            projects,
            many=True,
        )

        return Response(
            {
                "success": True,
                "count": projects.count(),
                "results": serializer.data,
            },
            status=status.HTTP_200_OK,
        )



class ConsultingPartnerPendingReviewsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if request.user.user_type != "consulting_partner":
            return Response(
                {
                    "detail": (
                        "Only consulting partners can access "
                        "pending reviews."
                    )
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        try:
            partner = request.user.partner_profile
        except PartnerProfile.DoesNotExist:
            return Response(
                {"detail": "Consulting Partner profile not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        documents = (
            ProjectDocument.objects
            .filter(
                project__assigned_partner=partner,
                status__in=["uploaded", "under_review"],
            )
            .select_related(
                "project",
                "project__business",
                "uploaded_by",
                "reviewed_by",
                "requirement",
            )
            .order_by("-created_at")
        )

        serializer = ProjectDocumentSerializer(
            documents,
            many=True,
            context={"request": request},
        )

        return Response(
            {
                "success": True,
                "count": documents.count(),
                "results": serializer.data,
            },
            status=status.HTTP_200_OK,
        )



class ConsultingPartnerSubmitVerificationView(APIView):
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def post(self, request, project_id):
        user = request.user

        if user.user_type != "consulting_partner":
            return Response(
                {"detail": "Only consulting partners can submit verification."},
                status=status.HTTP_403_FORBIDDEN,
            )

        try:
            partner = user.partner_profile
        except PartnerProfile.DoesNotExist:
            return Response(
                {"detail": "Consulting Partner profile not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        try:
            project = (
                Project.objects
                .select_for_update()
                .get(pk=project_id, assigned_partner=partner)
            )
        except Project.DoesNotExist:
            return Response(
                {"detail": "Project not found or not assigned to you."},
                status=status.HTTP_404_NOT_FOUND,
            )

        if project.stage not in ["partner_assigned", "partner_review"]:
            return Response(
                {
                    "detail": (
                        "This project is not currently available "
                        "for partner verification."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        result = request.data.get("result")
        note = request.data.get("note", "")

        allowed_results = {"verified", "requires_change"}

        if result not in allowed_results:
            return Response(
                {
                    "result": (
                        "Choose 'verified' or 'requires_change'."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not isinstance(note, str):
            return Response(
                {"note": "Enter a valid text note."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        note = note.strip()

        if result == "requires_change" and not note:
            return Response(
                {
                    "note": (
                        "Please explain why changes are required."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        documents = ProjectDocument.objects.filter(project=project)

        # A Verified result requires every uploaded document to be approved.
        if result == "verified":
            non_approved = documents.exclude(status="approved")

            if non_approved.exists():
                return Response(
                    {
                        "detail": (
                            "All project documents must be approved "
                            "before submitting a Verified result."
                        ),
                        "documents_not_approved": list(
                            non_approved.values(
                                "id", "document_name", "status"
                            )
                        ),
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

        old_stage = project.stage
        new_stage = "final_admin_review"

        project.partner_review_result = result
        project.partner_review_note = note
        project.partner_reviewed_at = timezone.now()
        project.stage = new_stage

        project.save(
            update_fields=[
                "partner_review_result",
                "partner_review_note",
                "partner_reviewed_at",
                "stage",
                "updated_at",
            ]
        )

        if old_stage != new_stage:
            ProjectStageHistory.objects.create(
                project=project,
                from_stage=old_stage,
                to_stage=new_stage,
                changed_by=user,
                internal_note=note,
            )

        notify_admins(
            title="Consultant Verification Submitted",
            message=(
                f"{partner.organization_name} has submitted "
                f"verification for project "
                f"'{project.project_name}'. "
                f"Final admin review is required."
            ),
            notification_type="consultant_verification_submitted",
            data={
                "project_id": project.id,
                "partner_id": partner.id,
                "reference_no": project.reference_no,
                "result": project.partner_review_result
            }
        )

        create_notification(
            recipient=project.business.user,
            title="Project Verification Submitted",
            message=(
                f"Your project '{project.project_name}' "
                f"has completed the consultant review stage "
                f"and is awaiting final admin review."
            ),
            notification_type="project_final_review_pending",
            data={
                "project_id": project.id,
                "reference_no": project.reference_no,
                "stage": project.stage
            }
        )

        return Response(
            {
                "success": True,
                "message": "Verification submitted for Admin final review.",
                "data": {
                    "project_id": project.id,
                    "reference_no": project.reference_no,
                    "result": project.partner_review_result,
                    "note": project.partner_review_note,
                    "reviewed_at": project.partner_reviewed_at,
                    "stage": project.stage,
                    "stage_label": project.get_stage_display(),
                },
            },
            status=status.HTTP_200_OK,
        )





class ConsultingPartnerCompletedReviewsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if request.user.user_type != "consulting_partner":
            return Response(
                {"detail": "Access denied."},
                status=status.HTTP_403_FORBIDDEN,
            )

        try:
            partner = request.user.partner_profile
        except PartnerProfile.DoesNotExist:
            return Response(
                {"detail": "Consulting Partner profile not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        projects = Project.objects.filter(
            assigned_partner=partner,
            stage__in=["approved", "rejected"],
            partner_review_result__isnull=False,
            admin_final_reviewed_at__isnull=False,
        ).select_related("business").order_by(
            "-admin_final_reviewed_at"
        )

        data = []

        for project in projects:
            data.append({
                "id": project.id,
                "reference_no": project.reference_no,
                "project_name": project.project_name,
                "business_name": str(project.business),
                "funding_target": project.funding_target,
                "consultant_result": project.partner_review_result,
                "consultant_note": project.partner_review_note,
                "consultant_reviewed_at": project.partner_reviewed_at,
                "final_result": project.stage,
                "completed_at": project.admin_final_reviewed_at,
            })

        return Response(data, status=status.HTTP_200_OK)




class ConsultingPartnerProfileView(APIView):
    permission_classes = [IsAuthenticated]

    def get_partner(self, request):
        if request.user.user_type != "consulting_partner":
            return None

        try:
            return request.user.partner_profile
        except PartnerProfile.DoesNotExist:
            return None

    def get(self, request):
        partner = self.get_partner(request)

        if partner is None:
            return Response(
                {"detail": "Consulting Partner profile not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = ConsultingPartnerProfileSerializer(partner)

        return Response(
            serializer.data,
            status=status.HTTP_200_OK,
        )

    def patch(self, request):
        partner = self.get_partner(request)

        if partner is None:
            return Response(
                {"detail": "Consulting Partner profile not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = ConsultingPartnerProfileSerializer(
            partner,
            data=request.data,
            partial=True,
        )

        if not serializer.is_valid():
            return Response(
                serializer.errors,
                status=status.HTTP_400_BAD_REQUEST,
            )

        serializer.save()

        return Response(
            {
                "message": "Profile updated successfully.",
                "data": serializer.data,
            },
            status=status.HTTP_200_OK,
        )



class ConsultingPartnerKYCDocumentView(APIView):
    permission_classes = [IsAuthenticated]

    ALLOWED_EXTENSIONS = {
        # PDF
        "pdf",
        # Images
        "jpg", "jpeg", "png", "webp",
        "heic", "heif", "bmp", "tiff", "tif",
        # Word documents
        "doc", "docx", "odt",
        # Excel documents
        "xls", "xlsx", "csv", "ods",
        # PowerPoint documents
        "ppt", "pptx", "odp",
        # Text documents
        "txt", "rtf",
    }

    MAX_FILE_SIZE = 5 * 1024 * 1024

    def get_partner(self, request):
        if request.user.user_type != "consulting_partner":
            return None

        try:
            return request.user.partner_profile
        except PartnerProfile.DoesNotExist:
            return None

    
    def get(self, request):
        partner = self.get_partner(request)

        if partner is None:
            return Response(
                {"detail": "Consulting Partner profile not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        documents = PartnerKYCDocument.objects.filter(
            partner=partner
        ).order_by("document_type")

        serializer = PartnerKYCDocumentSerializer(
            documents,
            many=True,
            context={"request": request},
        )

        # All six KYC document types defined in the model.
        all_document_types = {
            choice[0]
            for choice in PartnerKYCDocument.DOCUMENT_TYPE_CHOICES
        }

        # Count documents that have been verified.
        verified_count = documents.filter(
            status="verified"
        ).count()

        # Count documents that need to be updated or re-uploaded.
        documents_requiring_update = documents.filter(
            status="requires_update"
        ).count()

        # Identify document types that have not been uploaded.
        uploaded_types = set(
            documents.values_list("document_type", flat=True)
        )

        missing_documents = [
            {
                "document_type": document_type,
                "document_type_display": display_name,
            }
            for document_type, display_name
            in PartnerKYCDocument.DOCUMENT_TYPE_CHOICES
            if document_type not in uploaded_types
        ]

        total_count = len(all_document_types)

        return Response(
            {
                "success": True,
                "count": documents.count(),
                "summary": {
                    "verified_count": verified_count,
                    "total_count": total_count,
                    "completion_text": f"{verified_count}/{total_count}",
                    "documents_requiring_update": (
                        documents_requiring_update
                    ),
                    "missing_documents": missing_documents,
                },
                "results": serializer.data,
            },
            status=status.HTTP_200_OK,
        )

    @transaction.atomic
    def post(self, request):
        partner = self.get_partner(request)

        if partner is None:
            return Response(
                {"detail": "Consulting Partner profile not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        
        # Get document type from frontend
        raw_document_type = request.data.get("document_type", "")

        if not isinstance(raw_document_type, str):
            return Response(
                {"document_type": "Enter a valid document type."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        document_type = raw_document_type.strip().lower()

        # Accept alternative frontend keys and display labels.
        # Convert them to existing database values.
        document_type_aliases = {
            "govt_id": "government_id",
            "government_id": "government_id",
            "government id": "government_id",
            "pan": "government_id",
            "aadhaar": "government_id",
            "passport": "government_id",

            "professional_certification": "professional_certification",
            "professional certification": "professional_certification",
            "professional_certificate": "professional_certification",

            "sebi_certificate": "sebi_certificate",
            "sebi_registration": "sebi_certificate",
            "sebi registration certificate": "sebi_certificate",

            "bank_proof": "bank_proof",
            "bank_account_proof": "bank_proof",
            "bank account proof": "bank_proof",

            "address_proof": "address_proof",
            "address proof": "address_proof",

            "agreement": "agreement",
            "nda": "agreement",
            "nda_signed_copy": "agreement",
            "signed_nda": "agreement",
            "agreement / nda signed copy": "agreement",
        }

        document_type = document_type_aliases.get(
            document_type,
            document_type
        )

        allowed_types = {
            choice[0]
            for choice in PartnerKYCDocument.DOCUMENT_TYPE_CHOICES
        }

        if document_type not in allowed_types:
            return Response(
                {
                    "document_type": (
                        "Choose a valid document type."
                    ),
                    "received_value": raw_document_type,
                    "allowed_types": sorted(allowed_types),
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        uploaded_file = request.FILES.get("file")


        if not uploaded_file:
            return Response(
                {"file": "Please select a file to upload."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        extension = uploaded_file.name.rsplit(".", 1)[-1].lower()

        if "." not in uploaded_file.name or extension not in self.ALLOWED_EXTENSIONS:
            return Response(
                {
                    "file": (
                        "Unsupported file format. Allowed formats: "
                        + ", ".join(sorted(self.ALLOWED_EXTENSIONS))
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        if uploaded_file.size > self.MAX_FILE_SIZE:
            return Response(
                {"file": "Maximum file size is 5 MB."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        document, created = PartnerKYCDocument.objects.update_or_create(
            partner=partner,
            document_type=document_type,
            defaults={
                "file": uploaded_file,
                "status": "pending",
                "admin_note": "",
            },
        )

        notify_admins(
            title=(
                "New Consultant KYC Document"
                if created
                else "Consultant KYC Document Updated"
            ),
            message=(
                f"{partner.organization_name} has submitted "
                f"a {document.get_document_type_display()} "
                f"document for review."
            ),
            notification_type="partner_kyc_uploaded",
            data={
                "partner_id": partner.id,
                "document_id": document.id,
                "document_type": document.document_type,
                "status": document.status
            }
        )

        serializer = PartnerKYCDocumentSerializer(
            document,
            context={"request": request},
        )

        return Response(
            {
                "success": True,
                "message": (
                    "KYC document uploaded successfully."
                    if created
                    else "KYC document replaced successfully."
                ),
                "data": serializer.data,
            },
            status=(
                status.HTTP_201_CREATED
                if created
                else status.HTTP_200_OK
            ),
        )



class AdminPartnerKYCDocumentReviewView(APIView):
    permission_classes = [IsAdminUser]


    @transaction.atomic
    def patch(self, request, document_id):
        try:
            document = PartnerKYCDocument.objects.select_for_update().get(
                pk=document_id
            )
        except PartnerKYCDocument.DoesNotExist:
            return Response(
                {"detail": "KYC document not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        new_status = request.data.get("status")
        admin_note = request.data.get("admin_note", "")

        allowed_statuses = {
            "under_review",
            "verified",
            "rejected",
            "requires_update",
        }

        if new_status not in allowed_statuses:
            return Response(
                {
                    "status": (
                        "Choose under_review, verified, "
                        "rejected, or requires_update."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not isinstance(admin_note, str):
            return Response(
                {"admin_note": "Enter a valid text note."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        admin_note = admin_note.strip()

        if new_status in {"rejected", "requires_update"} and not admin_note:
            return Response(
                {
                    "admin_note": (
                        "A note is required when rejecting a "
                        "document or requesting an update."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )


        old_status = document.status
        old_note = document.admin_note
        document.status = new_status
        document.admin_note = admin_note
        document.save(update_fields=["status", "admin_note", "updated_at"])

        if old_status != new_status or old_note != admin_note:
    
            messages = {
                "under_review": (
                    "KYC Document Under Review",
                    "Your KYC document is under review."
                ),

                "verified": (
                    "KYC Document Verified",
                    "Your KYC document has been successfully verified."
                ),

                "rejected": (
                    "KYC Document Rejected",
                    "Your KYC document has been rejected. "
                    "Please check the admin feedback."
                ),

                "requires_update": (
                    "KYC Document Update Required",
                    "Please update your KYC document "
                    "according to the admin feedback."
                ),
            }

            title, message = messages[new_status]

            create_notification(
                recipient=document.partner.user,
                title=title,
                message=(
                    f"{document.get_document_type_display()}: "
                    f"{message}"
                ),
                notification_type=f"partner_kyc_{new_status}",
                data={
                    "partner_id": document.partner_id,
                    "document_id": document.id,
                    "document_type": document.document_type,
                    "status": new_status
                }
            )

        serializer = PartnerKYCDocumentSerializer(
            document,
            context={"request": request},
        )

        return Response(
            {
                "success": True,
                "message": "KYC document review updated successfully.",
                "data": serializer.data,
            },
            status=status.HTTP_200_OK,
        )



class PartnerUpdateView(APIView):
    permission_classes = [IsAdminUser]

    @transaction.atomic
    def patch(self, request, pk):
        try:
            partner = (
                PartnerProfile.objects
                .select_related("user")
                .get(pk=pk)
            )
        except PartnerProfile.DoesNotExist:
            return Response(
                {"detail": "Funding Partner not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = PartnerUpdateSerializer(
            partner,
            data=request.data,
            partial=True,
        )

        if not serializer.is_valid():
            return Response(
                serializer.errors,
                status=status.HTTP_400_BAD_REQUEST,
            )

        partner = serializer.save()

        return Response(
            {
                "message": "Funding Partner updated successfully.",
                "partner": PartnerDetailSerializer(partner).data,
            },
            status=status.HTTP_200_OK,
        )

class PartnerKYCDocumentDownloadView(APIView):
    
    permission_classes = [IsAuthenticated]

    def get(self, request, document_id):

        document = get_object_or_404(
            PartnerKYCDocument.objects.select_related("partner"),
            pk=document_id,
        )

        user = request.user

        is_admin = user.is_staff or user.is_superuser

        is_owner = (
            user.user_type == "consulting_partner"
            and document.partner.user_id == user.id
        )

        if not is_admin and not is_owner:
            return Response(
                {
                    "detail": "You do not have permission to download this KYC document."
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        return download_document(document.file)