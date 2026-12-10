import re
from app.api.mines.response_models import PERMIT_CONDITION_TEMPLATE_MODEL
from app.api.mines.permits.permit.models.permit import Permit
from app.api.mines.mine.models.mine import Mine
from app.api.mines.permits.permit_amendment.models.permit_amendment import PermitAmendment
from app.api.constants import MAJOR_MINES_OFFICE_EMAIL, MAX_PERMIT_CONDITION_LEVELS, MAX_PERMIT_CONDITION_LEVELS_MESSAGE
from app.api.parties.party.models.party import Party
from datetime import datetime
from flask_restx import marshal
from werkzeug.exceptions import BadRequest, NotFound
from app.api.utils.helpers import create_image_with_aspect_ratio, format_datetime_to_string, format_currency

SIGNATURE_IMAGE_HEIGHT_INCHES = 0.8

PERMIT_PACKAGE_FILE_TOKEN_PATTERN = re.compile(r'\{permit_package_file:([^{}]+)\}')
BROKEN_PERMIT_PACKAGE_FILE_REFERENCE_TEXT = 'Reference unavailable'
LOCKED_PERMIT_PACKAGE_ORDER_LABEL = '1.1'
# {permit_package_file:now-application} always resolves to the current system-generated NoW document
# Must match NOW_APPLICATION_FILE_REFERENCE in conditionTokenParser.ts.
NOW_APPLICATION_FILE_REFERENCE = 'now-application'
TECHNICAL_REVIEW_NTR_DESCRIPTION = (
    'This document was automatically created when Technical Review was completed.')


def _technical_review_ever_completed(now_application):
    """
    Mirrors the front-end's technicalReviewEverCompleted check in getNowApplicationDocument
    (permitPackageDocuments.ts) - true once Technical Review has completed at least once, via
    either the current progress end_date or (for cases where progress has since been reset/
    changed) a system-generated NTR doc still carrying the "Technical Review was completed"
    description.
    """
    rev_progress = next(
        (p for p in now_application.application_progress
         if p.application_progress_status_code == 'REV'), None)
    if rev_progress and rev_progress.end_date:
        return True
    return any(
        doc.now_application_document_type_code == 'NTR' and doc.is_system_generated
        and doc.description == TECHNICAL_REVIEW_NTR_DESCRIPTION
        for doc in now_application.documents)

def get_default_disturbance_or_cost(obj, field, currency=False):
    if obj is not None:
        data = getattr(obj, field)
        if currency:
            return format_currency(data)
        else:
            return str(data) if data is not None else '0'
    else:
        return ' '
        
def transform_variables_to_data(now_application, permit_amendment, mine, total_liability):
    return {
        'mine_name': now_application.mine_name,
        'mine_no': now_application.mine_no,
        'application_type': now_application.notice_of_work_type.description,
        'proposed_annual_maximum_tonnage': str(now_application.proposed_annual_maximum_tonnage) if now_application.proposed_annual_maximum_tonnage is not None else ' ',
        'issue_date': format_datetime_to_string(permit_amendment.issue_date),
        'application_dated': format_datetime_to_string(now_application.submitted_date),
        'application_last_updated_date': format_datetime_to_string(now_application.last_updated_date) if now_application.last_updated_date else now_application.submitted_date,
        'authorization_end_date': format_datetime_to_string(permit_amendment.authorization_end_date),
        'permit_no': permit_amendment.permit_no,
        'liability_adjustment': format_currency(now_application.liability_adjustment),
        'total_liability': format_currency(total_liability),
        'security_received_date': format_datetime_to_string(now_application.security_received_date),
        'regional_mine_inbox': mine.region.regional_contact_office.email,
        'major_mine_inbox': MAJOR_MINES_OFFICE_EMAIL,
        'hectare_unit': 'ha',
        'cut_lines_polarization_survey.cost': get_default_disturbance_or_cost(now_application.cut_lines_polarization_survey, 'reclamation_cost', True),
        'cut_lines_polarization_survey.total': get_default_disturbance_or_cost(now_application.cut_lines_polarization_survey, 'calculated_total_disturbance'),
        'settling_pond.total': get_default_disturbance_or_cost(now_application.settling_pond, 'calculated_total_disturbance'),
        'settling_pond.cost': get_default_disturbance_or_cost(now_application.settling_pond, 'reclamation_cost', True),
        'sand_gravel_quarry_operation.total': get_default_disturbance_or_cost(now_application.sand_gravel_quarry_operation, 'calculated_total_disturbance'),
        'sand_gravel_quarry_operation.cost': get_default_disturbance_or_cost(now_application.sand_gravel_quarry_operation, 'reclamation_cost', True),
        'underground_exploration.total': get_default_disturbance_or_cost(now_application.underground_exploration, 'calculated_total_disturbance'),
        'underground_exploration.cost': get_default_disturbance_or_cost(now_application.underground_exploration, 'reclamation_cost', True),
        'camp.total': get_default_disturbance_or_cost(now_application.camp, 'calculated_total_disturbance'),
        'camp.cost': get_default_disturbance_or_cost(now_application.camp, 'reclamation_cost', True),
        'exploration_surface_drilling.cost': get_default_disturbance_or_cost(now_application.exploration_surface_drilling, 'reclamation_cost', True),
        'exploration_surface_drilling.total': get_default_disturbance_or_cost(now_application.exploration_surface_drilling, 'calculated_total_disturbance'),
        'mechanical_trenching.total': get_default_disturbance_or_cost(now_application.mechanical_trenching, 'calculated_total_disturbance'),
        'mechanical_trenching.cost': get_default_disturbance_or_cost(now_application.mechanical_trenching, 'reclamation_cost', True),
        'surface_bulk_sample.total': get_default_disturbance_or_cost(now_application.surface_bulk_sample, 'calculated_total_disturbance'),
        'surface_bulk_sample.cost': get_default_disturbance_or_cost(now_application.surface_bulk_sample, 'reclamation_cost', True),
        'placer_operation.total': get_default_disturbance_or_cost(now_application.placer_operation, 'calculated_total_disturbance'),
        'placer_operation.cost': get_default_disturbance_or_cost(now_application.placer_operation, 'reclamation_cost', True),
        'exploration_access.total': get_default_disturbance_or_cost(now_application.exploration_access, 'calculated_total_disturbance'),
        'exploration_access.cost': get_default_disturbance_or_cost(now_application.exploration_access, 'reclamation_cost', True),
    }

def _ordered_permit_package_documents(now_application):
    """
    Mirrors the front-end's getOrderedPermitPackageDocuments (permitPackageDocuments.ts) so a
    {permit_package_file:<guid>} token resolves to the same label shown in the Condition Data
    Variable picker. The locked, system-generated NTR row (identified by
    now_application.locked_ntr_guid, the same lookup the front-end uses via
    getLockedSystemNtrDoc) always sorts first and is always "1.1" - but only once the
    front-end's own criteria for that row are met (application_type_code == 'NOW' and Technical
    Review has completed at least once - see _technical_review_ever_completed); otherwise a doc
    is numbered like any other document until eligible, matching getNowApplicationDocument
    exactly, so the two implementations can't disagree on which row (if any) is "1.1".

    Figures and Documents are numbered as two independent sequences, not one combined list:
    final_package_order is scoped per type.

    Falls back to the file name when a file has no title - Core requires a title before issuing,
    but only for permits with conditions in Core, and only since 2021.

    Callers that resolve more than one token for the same now_application (nearly all of them -
    a permit condition can easily carry a dozen tokens across nested sub-conditions) should call
    this once via build_permit_package_file_label_map and reuse the result, rather than calling it
    per token.
    """
    is_locked_row_eligible = (
        now_application.application_type_code == 'NOW'
        and _technical_review_ever_completed(now_application))
    locked_ntr_guid = now_application.locked_ntr_guid if is_locked_row_eligible else None

    locked = None
    figures = []
    documents = []

    def _bucket_for(type_code):
        return figures if type_code == 'FIGURE' else documents

    for doc in now_application.documents:
        if not doc.is_final_package:
            continue
        if locked_ntr_guid and str(doc.now_application_document_xref_guid) == locked_ntr_guid:
            locked = doc
            continue
        file_name = doc.mine_document.document_name if doc.mine_document else None
        _bucket_for(doc.permit_package_document_type_code).append(
            (doc.final_package_order, str(doc.now_application_document_xref_guid),
             doc.preamble_title or file_name))

    for doc in now_application.get_filtered_submissions_documents(now_application):
        if doc.get('is_final_package') and doc.get('now_application_document_xref_guid'):
            _bucket_for(doc.get('permit_package_document_type_code')).append(
                (doc.get('final_package_order'), doc['now_application_document_xref_guid'],
                 doc.get('preamble_title') or doc.get('document_name')))

    figures.sort(key=lambda entry: entry[0] if entry[0] is not None else 0)
    documents.sort(key=lambda entry: entry[0] if entry[0] is not None else 0)

    ordered = []
    if locked is not None:
        ordered.append(
            (LOCKED_PERMIT_PACKAGE_ORDER_LABEL, str(locked.now_application_document_xref_guid),
             locked.preamble_title or 'Notice of Work Application', 'DOCUMENT'))
    for index, (_, guid, title) in enumerate(documents):
        ordered.append((f'1.{index + 2}', guid, title, 'DOCUMENT'))
    for index, (_, guid, title) in enumerate(figures):
        ordered.append((str(index + 1), guid, title, 'FIGURE'))

    return tuple(ordered)


def build_permit_package_file_label_map(now_application):
    """
    Builds the {guid: "Permit Document 1.N, Title" | "Figure N, Title"} map once per pass (one now_application), rather
    than having each {permit_package_file:<guid>} token independently recomputing
    _ordered_permit_package_documents (including a call to get_filtered_submissions_documents)
    from scratch. Callers (transform_permit, the issuance status resource, the CLI export) build
    this once and pass it down through replace_condition_value_with_data.
    """
    if not now_application:
        return {}
    label_map = {
        guid: format_permit_package_file_label(label, title, type_code)
        for label, guid, title, type_code in _ordered_permit_package_documents(now_application)
    }
    current_now_application_label = label_map.get(now_application.locked_ntr_guid)
    if current_now_application_label is not None:
        label_map[NOW_APPLICATION_FILE_REFERENCE] = current_now_application_label
    return label_map


def format_permit_package_file_label(order_label, title, type_code):
    """
    "Figure N, Title" for a Figure, "Permit Document 1.N, Title" for a Document (or an untagged file).
    This is the reference text printed into issued permit conditions, so anything else showing a permit package file's reference should use it too.
    """
    return f'{format_permit_package_file_reference(order_label, type_code)}, {title}'


def format_permit_package_file_reference(order_label, type_code):
    """"Figure N" for a Figure, "Permit Document 1.N" for a Document (or an untagged file)."""
    prefix = 'Figure' if type_code == 'FIGURE' else 'Permit Document'
    return f'{prefix} {order_label}'


def get_permit_package_files(now_application):
    """
    The permit package files in the order and with the references used in the issued permit, each
    with its mine_document so it can be opened (e.g. MineSpace's Permit Package column).
    """
    if not now_application:
        return []

    mine_documents_by_guid = {
        str(doc.now_application_document_xref_guid): doc.mine_document
        for doc in [*now_application.documents, *now_application.imported_submission_documents]
    }

    files = []
    for order_label, guid, title, type_code in _ordered_permit_package_documents(now_application):
        files.append({
            'now_application_document_xref_guid': guid,
            'permit_package_document_type_code': type_code,
            'order_label': order_label,
            'title': title,
            'reference': format_permit_package_file_reference(order_label, type_code),
            'label': format_permit_package_file_label(order_label, title, type_code),
            'mine_document': mine_documents_by_guid.get(guid),
        })

    # The issued permit's preamble lists Figures before Documents, so the files are returned in that order too
    return sorted(files, key=lambda file: file['permit_package_document_type_code'] != 'FIGURE')


def resolve_permit_package_file_reference(guid, label_map):
    return (label_map or {}).get(guid)


def resolve_permit_package_file_tokens(text, label_map):
    if not text or label_map is None:
        return text

    def _replace(match):
        label = resolve_permit_package_file_reference(match.group(1), label_map)
        return label if label is not None else BROKEN_PERMIT_PACKAGE_FILE_REFERENCE_TEXT

    return PERMIT_PACKAGE_FILE_TOKEN_PATTERN.sub(_replace, text)


def replace_condition_value_with_data(condition, condition_var, label_map=None):
    pattern = r'\b({})\b'.format('|'.join(sorted(re.escape(k) for k in condition_var)))
    condition = re.sub(
        pattern, lambda m: condition_var.get(m.group(0)), condition,
        flags=re.IGNORECASE)
    condition = resolve_permit_package_file_tokens(condition, label_map)
    return condition.translate({
        ord('{'): None,
        ord('}'): None
    })

def calculate_liability(now_application):
    # If amendment, get sum total security adjustment
    if not now_application.is_new_permit:
        permit_amendment = PermitAmendment.find_by_now_application_guid(
            now_application.now_application_guid)
        associated_permit = Permit.find_by_permit_id(
            permit_amendment.mine_permit_xref.permit_id)
        return float(now_application.liability_adjustment or 0) + float(
            associated_permit.assessed_liability_total or 0)
    else:
        return float(now_application.liability_adjustment or 0)

def validate_issuing_inspector(now_application):
    if not now_application.issuing_inspector:
        raise Exception('No Issuing Inspector has been assigned')
    if not now_application.issuing_inspector.signature:
        raise Exception('No signature for the Issuing Inspector has been provided')

def find_condition_beyond_max_level(conditions, level=1):
    """Returns the first condition nested deeper than the permit template can render, or None."""
    for condition in conditions:
        if level > MAX_PERMIT_CONDITION_LEVELS:
            return condition
        too_deep = find_condition_beyond_max_level(condition.sub_conditions, level + 1)
        if too_deep:
            return too_deep
    return None

def validate_permit_condition_levels(permit_amendment):
    # Conditions deeper than the template supports would be silently left out of the permit document
    too_deep = find_condition_beyond_max_level(permit_amendment.conditions)
    if too_deep:
        text = (too_deep.condition or '').strip()
        snippet = text if len(text) <= 80 else f'{text[:80]}...'
        raise BadRequest(f'{MAX_PERMIT_CONDITION_LEVELS_MESSAGE}. Please restructure the condition "{snippet}" before generating the permit.')

def replace_nested_conditions(section_data, condition_variables, label_map=None):
    for sub_condition in section_data['sub_conditions']:
        sub_condition['condition'] = replace_condition_value_with_data(
            sub_condition['condition'], condition_variables, label_map)
        replace_nested_conditions(sub_condition, condition_variables, label_map)

# Transform template data for "Working Permit" (PMT) or "Working Permit for Amendment" (PMA)
def transform_permit(template_data, now_application):
    is_draft = False
    permit_amendment = None
    if now_application.active_permit:
        permit_amendment = now_application.active_permit
    elif now_application.draft_permit:
        permit_amendment = now_application.draft_permit
        is_draft = template_data.get('is_draft', True)
    elif now_application.remitted_permit:
        permit_amendment = now_application.remitted_permit
    else:
        raise Exception('Notice of Work has no permit')

    validate_issuing_inspector(now_application)
    validate_permit_condition_levels(permit_amendment)

    if not is_draft:
        template_data['images'] = {
            'issuing_inspector_signature':
            create_image_with_aspect_ratio(
                now_application.issuing_inspector.signature,
                height=SIGNATURE_IMAGE_HEIGHT_INCHES)
        }

    template_data['is_amendment'] = not now_application.is_new_permit

    template_data['is_draft'] = is_draft

    template_data['latitude'] = str(now_application.latitude)
    template_data['longitude'] = str(now_application.longitude)
    template_data['mine_name'] = now_application.mine_name

    mine = Mine.find_by_mine_no(now_application.mine_no)
    if mine is None:
        raise NotFound('Mine not found')

    total_liability = calculate_liability(now_application)
    template_data['security_adjustment'] = format_currency(total_liability)

    # Replace variables in conditions with  NoW data or Permit data
    condition_variables = transform_variables_to_data(now_application, permit_amendment, mine,
                                                        total_liability)
    label_map = build_permit_package_file_label_map(now_application)

    template_data['preamble_text'] = replace_condition_value_with_data(
        template_data['preamble_text'], condition_variables, label_map)
    conditions = permit_amendment.conditions
    conditions_template_data = {}
    for section in conditions:
        # replace section title variables with data
        section.condition = replace_condition_value_with_data(section.condition,
                                                                condition_variables, label_map)
        category_code = section.condition_category_code
        if not conditions_template_data.get(category_code):
            conditions_template_data[category_code] = []
        section_data = marshal(section, PERMIT_CONDITION_TEMPLATE_MODEL)

        replace_nested_conditions(section_data, condition_variables, label_map)
        conditions_template_data[category_code].append(section_data)
    template_data['conditions'] = conditions_template_data

    return template_data

# Transform template data for "Acknowledgement Letter" (CAL), "Withdrawal Letter" (WDL), "Rejection Letter" (RJL), and "Permit Enclosed Letter" (NPE)
def transform_letter(template_data, now_application, now_application_document_type_code):
    if now_application_document_type_code in ('CAL', 'NPE'):
        organization = Party.find_by_name(template_data['proponent_name'])
        date_display_format = '%B %-d, %Y'
        template_data['letter_dt'] = datetime.strptime(template_data["letter_dt"], '%b %d %Y').strftime(date_display_format)
        template_data['application_dt'] = datetime.strptime(template_data["application_dt"], '%b %d %Y').strftime(date_display_format)
        if template_data.get('start_date') and template_data['start_date'] != "Invalid date":
            template_data['start_date'] = datetime.strptime(template_data["start_date"], '%Y-%m-%d').strftime(date_display_format)
        if template_data.get('end_date') and template_data['end_date'] != "Invalid date":
            template_data['end_date'] = datetime.strptime(template_data["end_date"], '%Y-%m-%d').strftime(date_display_format)
        template_data['organization_email'] = organization.email if organization else None

    validate_issuing_inspector(now_application)
    agent_contact = next(
        (contact for contact in now_application.contacts if contact.mine_party_appt_type_code == 'AGT'),
        None
    )
    template_data['agent_email'] = agent_contact.party.email if agent_contact else None

    template_data['images'] = {
        'issuing_inspector_signature':
        create_image_with_aspect_ratio(
            now_application.issuing_inspector.signature,
            height=SIGNATURE_IMAGE_HEIGHT_INCHES)
    }

    return template_data