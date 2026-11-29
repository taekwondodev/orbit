import collections
import dataclasses
import datetime

from django.utils import timezone
from django.utils.functional import Promise
from django.utils.translation import gettext_lazy as _
from horizon.utils import filters

GROUPS = (
    ('active', _('Active'), ('ACTIVE',)),
    ('starting', _('Starting'), ('RESERVING', 'BUILDING')),
    ('error', _('Error'), ('ERROR',)),
    ('deleting', _('Deleting'), ('DELETING',)),
)

STATUS_GROUP = {
    status: key for key, _, statuses in GROUPS for status in statuses
}

ACTIVITY_DAYS = 14


@dataclasses.dataclass(frozen=True)
class Group:
    key: str
    label: str | Promise
    count: int


@dataclasses.dataclass(frozen=True)
class Day:
    date: datetime.date
    count: int
    percent: int


@dataclasses.dataclass(frozen=True)
class Overview:
    groups: tuple
    vcpus: int
    memory_gib: float
    disk_gb: int
    days: tuple
    created_last_week: int


def group_of(status):
    return STATUS_GROUP.get(status)


def summarize(orbs, today):
    holding = [orb for orb in orbs if orb.status in STATUS_GROUP]
    by_group = collections.Counter(STATUS_GROUP[orb.status] for orb in holding)
    groups = tuple(
        Group(key, label, by_group[key]) for key, label, _ in GROUPS
    )
    by_day = collections.Counter(
        timezone.localtime(filters.parse_isotime(orb.created_at)).date()
        for orb in orbs
    )
    window = [
        today - datetime.timedelta(days=offset)
        for offset in range(ACTIVITY_DAYS - 1, -1, -1)
    ]
    busiest = max((by_day[day] for day in window), default=0) or 1
    days = tuple(
        Day(day, by_day[day], round(100 * by_day[day] / busiest))
        for day in window
    )
    return Overview(
        groups=groups,
        vcpus=sum(orb.size['vcpus'] for orb in holding),
        memory_gib=sum(orb.size['memory_mb'] for orb in holding) / 1024,
        disk_gb=sum(orb.size['disk_gb'] for orb in holding),
        days=days,
        created_last_week=sum(day.count for day in days[-7:]),
    )
