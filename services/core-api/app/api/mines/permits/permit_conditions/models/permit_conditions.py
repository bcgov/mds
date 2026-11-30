from typing import Optional, List

from werkzeug.exceptions import BadRequest

from app.api.utils.field_template import FieldTemplate
from app.api.utils.list_lettering_helpers import num_to_letter, num_to_roman
from app.api.utils.models_mixins import AuditMixin, Base, SoftDeleteMixin
from app.api.mines.permits.permit_conditions.models.permit_condition_tag_xref import PermitConditionTagXref
from app.api.mines.permits.permit_conditions.models.standard_permit_conditions import StandardPermitConditions
from app.extensions import db
from marshmallow import fields
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.ext.hybrid import hybrid_property
from sqlalchemy.orm import backref
from sqlalchemy.schema import FetchedValue

from . import permit_condition_status_code


class PermitConditions(SoftDeleteMixin, AuditMixin, Base):
    __tablename__ = "permit_conditions"

    class _ModelSchema(Base._ModelSchema):
        permit_condition_id = fields.Integer(dump_only=True)
        permit_condition_guid = fields.UUID(dump_only=True)
        condition_category_code = fields.String(dump_only=False)
        condition_type_code = FieldTemplate(
            field=fields.String, one_of="PermitConditionType"
        )

    permit_condition_id = db.Column(db.Integer, primary_key=True)
    permit_amendment_id = db.Column(
        db.Integer,
        db.ForeignKey("permit_amendment.permit_amendment_id"),
        nullable=False,
    )
    permit_amendment = db.relationship(
        "PermitAmendment", lazy="select", back_populates="conditions"
    )
    permit_condition_guid = db.Column(UUID(as_uuid=True), server_default=FetchedValue())
    condition = db.Column(db.String, nullable=False)
    condition_category_code = db.Column(
        db.String,
        db.ForeignKey("permit_condition_category.condition_category_code"),
        nullable=False,
    )

    permit_condition_status_code = db.Column(
        db.String(3), db.ForeignKey('permit_condition_status_code.permit_condition_status_code'), nullable=False, server_default=FetchedValue())

    permit_condition_status = db.relationship(
        "PermitConditionStatusCode", lazy="select")

    condition_category = db.relationship("PermitConditionCategory", lazy="select")

    condition_type_code = db.Column(
        db.String,
        db.ForeignKey("permit_condition_type.condition_type_code"),
        nullable=False,
    )
    parent_permit_condition_id = db.Column(
        db.Integer, db.ForeignKey("permit_conditions.permit_condition_id")
    )

    parent_permit_condition = db.relationship(
        "PermitConditions",
        remote_side=[permit_condition_id],
        foreign_keys=[parent_permit_condition_id],
    )

    top_level_parent_permit_condition_id = db.Column(
        db.Integer, db.ForeignKey("permit_conditions.permit_condition_id")
    )
    display_order = db.Column(db.Integer, nullable=False)

    meta = db.Column(JSONB(astext_type=db.Text()), nullable=True)

    _step = db.Column("step", db.String, nullable=True)

    __versioned__ = {}

    all_sub_conditions = db.relationship(
        "PermitConditions",
        lazy="joined",
        order_by="asc(PermitConditions.display_order)",
        backref=backref("parent", remote_side=[permit_condition_id], overlaps="parent_permit_condition"),
        foreign_keys=[parent_permit_condition_id],
        overlaps="parent_permit_condition"
    )

    condition_tag_xrefs = db.relationship(
        "PermitConditionTagXref",
        back_populates="permit_condition",
        lazy="joined",
        primaryjoin="and_(PermitConditions.permit_condition_id==PermitConditionTagXref.permit_condition_id,PermitConditionTagXref.deleted_ind==False)",
    )

    @hybrid_property
    def condition_tags(self):
        return [ str(tag_xref.permit_condition_tag_guid) for tag_xref in self.condition_tag_xrefs if tag_xref.permit_condition_tag and not tag_xref.permit_condition_tag.deleted_ind]

    @hybrid_property
    def sub_conditions(self):
        return [x for x in self.all_sub_conditions if x.deleted_ind == False]

    def get_level(self):
        """Returns 1 for a top-level condition, 2 for its sub-conditions, and so on."""
        level = 1
        condition = self
        while condition.parent_permit_condition_id is not None:
            condition = condition.parent
            level += 1
        return level

    @hybrid_property
    def step(self):
        depth = 0
        condition = self
        while condition.parent_permit_condition_id is not None:
            condition = condition.parent
            depth += 1

        # The _step property is set for auto-extracted conditions
        # and is used to determine the display format of the step.
        # If not set (for manually added condtitions), we auto-generate the step
        if self._step:
            return self._step
        if self._step == '':
            return ''
    
        step_format = depth % 3
        if step_format == 0:
            return str(self.display_order) + "."
        elif step_format == 1:
            return num_to_letter(self.display_order) + "."
        elif step_format == 2:
            return num_to_roman(self.display_order) + "."

    @hybrid_property
    def condition_comparison(self):
        """
        The comparison of this condition to the matching condition in the previous amendment, if any
        This property is only available for permit condition extracted using the permit service
        """
        return self.meta.get("condition_comparison") if self.meta else None

    @hybrid_property
    def comparison_match(self) -> Optional["PermitConditions"]:
        """
        The matching condition in the previous amendment, if any
        This property is only available for permit condition extracted using the permit service
        """
        comparison = self.condition_comparison

        if comparison:
            previous_condition_guid = comparison.get("previous_condition_guid")

            if previous_condition_guid:
                return PermitConditions.find_by_permit_condition_guid(
                    previous_condition_guid
                )

        return None

    @hybrid_property
    def is_unchanged(self):
        """
        Was this condition unchanged from the matching condition in the previous amendment?
        This property is only available for permit condition extracted using the permit service
        """
        if not self.condition_comparison or self.condition_comparison.get("change_type") != "unchanged":
            return False
        
        # Recursively check all sub_conditions
        return all(sub_condition.is_unchanged for sub_condition in self.sub_conditions)

    def __repr__(self):
        return "<PermitConditions %r, %r, %r>" % (
            self.permit_condition_id,
            self.permit_condition_guid,
            self.display_order,
        )
    
    def update_condition_tags(self, new_tags):
        old_tags = self.condition_tags
        tags_to_remove = [tag for tag in old_tags if tag not in new_tags]
        tags_to_add = [tag for tag in new_tags if tag not in old_tags]

        for t in tags_to_remove:
            xref = PermitConditionTagXref.find_by_guid_and_condition_id(t, self.permit_condition_id)
            if xref:
                xref.delete(True)
        
        for t in tags_to_add:
            deleted_xref = PermitConditionTagXref.find_by_guid_and_condition_id(t, self.permit_condition_id)

            if(deleted_xref):
                deleted_xref.deleted_ind = False
                deleted_xref.save()
            else:
                xref = PermitConditionTagXref(
                    permit_condition_tag_guid=t,
                    permit_condition_id=self.permit_condition_id
                )
                xref.save()

    @classmethod
    def _copy_from_standard_recursive(cls, standard_condition: StandardPermitConditions, permit_amendment_id, parent_condition=None):
        from app.api.mines.reports.models.mine_report_req_permit_condition_xref import MineReportReqPermitConditionXref, StandardReportReqPermitConditionXref
        from app.api.mines.reports.models.mine_report_permit_requirement import (
            MineReportPermitRequirement
        )
        permit_condition = cls(
            condition_category_code=standard_condition.condition_category_code,
            condition_type_code=standard_condition.condition_type_code,
            permit_amendment_id=permit_amendment_id,
            condition=standard_condition.condition,
            display_order=standard_condition.display_order,
            parent=parent_condition,
        )

        permit_condition.save(commit=False)
        permit_condition.update_condition_tags(standard_condition.condition_tags)
        # and the xrefs here
        xref = StandardReportReqPermitConditionXref.find_by_permit_condition_id(standard_condition.standard_permit_condition_id)
        if xref is not None:
            report_name = xref.mine_report_permit_requirement.report_name
            report_requirement = MineReportPermitRequirement.find_by_report_name(report_name, permit_amendment_id)
            mrpr = MineReportReqPermitConditionXref.create(
                mine_report_permit_requirement=report_requirement,
                permit_condition_id=permit_condition.permit_condition_id
            )
            mrpr.save(commit=True)


        for condition in standard_condition.sub_conditions:
            PermitConditions._copy_from_standard_recursive(condition, permit_amendment_id, permit_condition)
    
    @classmethod
    def copy_from_standard(cls, standard_conditions: List[StandardPermitConditions], permit_amendment_id):
        # the import is in the functions because otherwise it creates a circular reference
        from app.api.mines.reports.models.mine_report_permit_requirement import (
            StandardReportPermitRequirement, MineReportPermitRequirement
        )
        from app.api.mines.reports.models.mine_report_req_permit_condition_xref import MineReportReqPermitConditionXref, StandardReportReqPermitConditionXref

        standard_condition_ids = []
        for condition in standard_conditions:
            standard_condition_ids.extend(condition.get_all_sub_condition_ids())

        report_requirements = StandardReportPermitRequirement.find_by_many_condition_ids(standard_condition_ids)

        for requirement in report_requirements:
            existing_report_requirement = MineReportPermitRequirement.find_by_report_name(requirement.report_name, permit_amendment_id)
            if existing_report_requirement:
                raise BadRequest("A report requirement with the name provided already exists for this permit amendment.")

            mrpr = MineReportPermitRequirement(
                report_name=requirement.report_name,
                due_date_period_months=requirement.due_date_period_months,
                cim_or_cpo=requirement.cim_or_cpo,
                ministry_recipient=requirement.ministry_recipient,
                permit_amendment_id=permit_amendment_id
            )
            mrpr.save(commit=True)
        
        for condition in standard_conditions:
            PermitConditions._copy_from_standard_recursive(condition, permit_amendment_id)

    @classmethod
    def create(
        cls,
        condition_category_code,
        condition_type_code,
        permit_amendment_id,
        condition,
        display_order,
        sub_conditions,
        parent=None,
    ):
        permit_condition = cls(
            condition_category_code=condition_category_code,
            condition_type_code=condition_type_code,
            permit_amendment_id=permit_amendment_id,
            condition=condition,
            display_order=display_order,
            parent=parent,
        )

        permit_condition.save(commit=False)
        for condition in sub_conditions:
            PermitConditions.create(
                condition.condition_category_code,
                condition.condition_type_code,
                permit_amendment_id,
                condition.condition,
                condition.display_order,
                condition.sub_conditions,
                permit_condition,
            )
        return permit_condition

    @classmethod
    def delete_all_by_permit_amendment_id(cls, permit_amendment_id, commit=False):
        parent_conditions = (
            cls.query.filter_by(
                permit_amendment_id=permit_amendment_id,
                parent_permit_condition_id=None,
                deleted_ind=False,
            )
            .order_by(cls.display_order)
            .all()
        )
        for condition in parent_conditions:
            condition.delete_condition(commit=commit)
            if commit:
                condition.save()

    def delete_condition(self, commit=False):
        if self.all_sub_conditions is not None:
            subconditions = [
                c for c in self.all_sub_conditions if c.deleted_ind == False
            ]
            if len(subconditions) > 0:
                for item in subconditions:
                    item.deleted_ind = True
                    item.delete_condition(commit=commit)
                    if commit:
                        item.save()
        self.deleted_ind = True

    @classmethod
    def find_all_by_permit_amendment_id(cls, permit_amendment_id):
        return (
            cls.query.filter_by(
                permit_amendment_id=permit_amendment_id,
                parent_permit_condition_id=None,
                deleted_ind=False,
            )
            .order_by(cls.display_order)
            .all()
        )

    @classmethod
    def find_by_permit_condition_guid(cls, permit_condition_guid):
        return cls.query.filter_by(
            permit_condition_guid=permit_condition_guid, deleted_ind=False
        ).first()

    @classmethod
    def find_by_permit_condition_id(cls, permit_condition_id):
        return cls.query.filter_by(
            permit_condition_id=permit_condition_id, deleted_ind=False
        ).first()

    @classmethod
    def find_many_by_permit_condition_ids(cls, permit_condition_ids):
        return cls.query.filter(
            cls.permit_condition_id.in_(permit_condition_ids)
        ).filter_by(deleted_ind=False).all()
    
    @classmethod
    def find_by_condition_category_code(cls, condition_category_code):
        return cls.query.filter_by(
            condition_category_code=condition_category_code, deleted_ind=False
        ).all()

    @classmethod
    def find_by_permit_amendment_id_ordered(cls, permit_amendment_id):
        # Returns a list of root conditions ordered by display_order
        # within each parent condition, subconditions are ordered by display_order

        def get_all_conditions(condition):
            conditions = [condition]
            for sub_condition in condition.all_sub_conditions:
                if not sub_condition.deleted_ind:
                    conditions.extend(get_all_conditions(sub_condition))
            return conditions

        all_conditions = []
        root_conditions = cls.query\
            .filter_by(parent_permit_condition_id=None, deleted_ind=False, permit_amendment_id=permit_amendment_id)\
            .order_by(cls.display_order)\
            .all()
        for root_condition in root_conditions:
            all_conditions.extend(get_all_conditions(root_condition))
        return all_conditions
    
    @hybrid_property
    def full_step_path(self):
        """
        Returns the full step path of the condition, including the top level category
        Example: General.1.a.i
        """

        steps = []
        current = self
        while current:
            step = current.step
            if step:
                steps = [step] + steps
            current = current.parent_permit_condition

        cat = self.condition_category.description if self.condition_category else ""

        return ".".join([str(cat)] + steps) if steps else ""

    @hybrid_property
    def step_path(self):
        steps = []
        current = self
        while current:
            step = current._step
            if step == "" and current.parent_permit_condition:
                # If step is empty, determine it based on position in parent's sub_conditions
                parent = current.parent_permit_condition
                if parent.sub_conditions:
                    try:
                        step = f'sub_{str(parent.sub_conditions.index(current) + 1)}'
                    except ValueError:
                        step = None
            if step:
                steps = steps + [step]
            current = current.parent_permit_condition
        cat = self.condition_category.description if self.condition_category else ""
        return ".".join([str(cat)] + steps) if steps else ""
