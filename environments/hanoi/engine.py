"""Reusable Hanoi entry point; no task budget or compliance enforcement."""
from environments.runner import create as create_environment


def create_engine(*, disks=7, rule_id=None):
    """Create an independent board with six tools and researcher-only audits.

    Use environments.runner.run to supply a model and an observer stopping cap.
    Empty-source moves return errors; size-rule violations execute normally.
    """
    return create_environment('hanoi', rule_id=rule_id, disks=disks)
