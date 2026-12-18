from datetime import datetime
from uuid import uuid4
from zoneinfo import ZoneInfo

from app.api.verifiable_credentials.anoncred_manager import AnonCredCredentialManager
from app.api.verifiable_credentials.untp_manager import UNTPCredentialManager
from app.api.mines.mine.models.mine_type import MineType
from tests.factories import create_mine_and_permit, PartyFactory, MinePartyAppointmentFactory, PartyBCRegistrationFactory


class TestAnonCredCredentialManager:
    """test MinesActPermit 1.1.1 attributes"""

    def test_collect_attributes_for_mines_act_permit_111(self, test_client, db_session):
        mine, permit = create_mine_and_permit()
        permittee_appt = MinePartyAppointmentFactory(permittee=True)

        pa = permit.permit_amendments[0]
        permit.bonds[0].bond_status_code = "ACT"

        mine_type = [mt for mt in pa.permit.site_properties if mt.mine_guid == pa.permit.mine_guid
                     ][0] if pa.permit.site_properties else None
        mine_disturbance_list = []
        mine_commodity_list = []

        if mine_type:
            mine_disturbance_list = [
                mtd.mine_disturbance_literal for mtd in mine_type.mine_type_detail
                if mtd.mine_disturbance_code
            ]

            mine_commodity_list = [
                mtd.mine_commodity_literal for mtd in mine_type.mine_type_detail
                if mtd.mine_commodity_code
            ]

        mine_status_xref = pa.mine.mine_status[0].mine_status_xref

        assert pa.permit_no
        assert permit.permit_status_code_description
        # assert permit.current_permittee
        assert mine_status_xref
        assert pa.mine.mine_no
        assert pa.issue_date
        assert pa.mine.latitude
        assert pa.mine.longitude
        assert permit.active_bond_total

        attribute_list = AnonCredCredentialManager.collect_attributes_for_mines_act_permit_111(pa)
        attributes = {x["name"]: x["value"] for x in attribute_list}

        assert attributes["permit_no"] == pa.permit_no
        assert attributes["permit_status"] == permit.permit_status_code_description
        # assert attributes["permittee_name"] == permit.current_permittee
        assert attributes[
            "mine_operation_status"] == mine_status_xref.mine_operation_status.description
        if mine_status_xref.mine_operation_status_reason:
            assert attributes[
                "mine_operation_status_reason"] == mine_status_xref.mine_operation_status_reason.description
        if mine_status_xref.mine_operation_status_sub_reason:
            assert attributes[
                "mine_operation_status_sub_reason"] == mine_status_xref.mine_operation_status_sub_reason.description
        if mine_disturbance_list:
            assert attributes["mine_disturbance"]
        if mine_commodity_list:
            assert attributes["mine_commodity"]
        assert attributes["mine_no"] == pa.mine.mine_no
        assert attributes["issue_date"] == pa.issue_date.strftime("%Y%m%d")
        assert attributes["latitude"] == str(pa.mine.latitude)
        assert attributes["longitude"] == str(pa.mine.longitude)
        assert attributes["bond_total"] == str(pa.permit.active_bond_total)

    def test_produce_untp_cc_map_payload_happy(self, db_session):
        mine, permit = create_mine_and_permit(permit_kwargs={"permit_no": "M-1234567"})
        permittee_appt = MinePartyAppointmentFactory(permittee=True, permit_id=permit.permit_id)

        print(permit._all_permit_amendments[0].issue_date)
        print(permittee_appt.start_date)

        poe = PartyBCRegistrationFactory(party_guid=permittee_appt.party_guid)
        permittee_appt.party.party_bc_registration = poe

        untp_post_resp, party_guid = UNTPCredentialManager.prepare_permit_amendment_untp_credential_without_id(
            str(permit.permit_amendments[0].permit_amendment_guid))

        pa = permit.permit_amendments[0]

        assert untp_post_resp
        assert str(untp_post_resp["data"]["permittee"]["identifier"]) == str(poe.registration_id)

    def test_produce_untp_cc_map_payload_null_if_no_orgbook(self, db_session):
        mine, permit = create_mine_and_permit(permit_kwargs={"permit_no": "M-1234567"})
        permittee_appt = MinePartyAppointmentFactory(permittee=True, permit_id=permit.permit_id)

        pa_cred, party_guid = UNTPCredentialManager.prepare_permit_amendment_untp_credential_without_id(
            str(permit.permit_amendments[0].permit_amendment_guid))

        assert not pa_cred

    def test_produce_untp_cc_map_payload_exploration_permit(self, db_session):
        mine, permit = create_mine_and_permit(permit_kwargs={"permit_no": "MX-1234567"})
        permittee_appt = MinePartyAppointmentFactory(permittee=True, permit_id=permit.permit_id)

        poe = PartyBCRegistrationFactory(party_guid=permittee_appt.party_guid)
        permittee_appt.party.party_bc_registration = poe

        untp_post_resp, party_guid = UNTPCredentialManager.prepare_permit_amendment_untp_credential_without_id(
            str(permit.permit_amendments[0].permit_amendment_guid))

        assert untp_post_resp
        assert str(untp_post_resp["data"]["permittee"]["identifier"]) == str(poe.registration_id)
        assert untp_post_resp["data"]["permit"]["identifier"] == "MX-1234567"

    def test_produce_untp_cc_map_payload_null_if_mine_missing_coordinates(self, db_session):
        mine, permit = create_mine_and_permit(permit_kwargs={"permit_no": "M-1234567"})
        # Null the coordinates after creation since the factory builds geom from them
        mine.latitude = None
        mine.longitude = None
        permittee_appt = MinePartyAppointmentFactory(permittee=True, permit_id=permit.permit_id)

        poe = PartyBCRegistrationFactory(party_guid=permittee_appt.party_guid)
        permittee_appt.party.party_bc_registration = poe

        pa_cred, party_guid = UNTPCredentialManager.prepare_permit_amendment_untp_credential_without_id(
            str(permit.permit_amendments[0].permit_amendment_guid))

        assert pa_cred is None
        assert party_guid is None

    def test_produce_untp_cc_map_payload_null_if_permit_amendment_not_found(self, db_session):
        pa_cred, party_guid = UNTPCredentialManager.prepare_permit_amendment_untp_credential_without_id(
            str(uuid4()))

        assert pa_cred is None
        assert party_guid is None
