from django.http import JsonResponse
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from django.views import generic
from horizon import exceptions, tables, views

from orbit.dashboard import client
from orbit.dashboard.exceptions import OrbitError
from orbit.dashboard.orbs import overview
from orbit.dashboard.orbs import tables as orbs_tables

ROW_ORDER = {
    'ERROR': 0,
    'RESERVING': 1,
    'BUILDING': 1,
    'ACTIVE': 2,
    'DELETING': 3,
}

STEP_HELP = (
    _('Blazar reserves the capacity'),
    _('Heat builds the network and the machine'),
    _('Host keys published, ready for SSH'),
)


class LiveViewMixin(generic.TemplateView):
    fragment_template: str

    @property
    def live(self):
        return self.request.GET.get('live') == '1'

    def _live_response(self, payload, status=200):
        response = JsonResponse(payload, status=status)
        response['Cache-Control'] = 'no-store'
        return response

    def get(self, request, *args, **kwargs):
        try:
            return super().get(request, *args, **kwargs)
        except OrbitError as error:
            if not self.live:
                raise
            return self._live_response({'error': str(error)}, error.status)

    def render_to_response(self, context, **response_kwargs):
        if not self.live:
            return super().render_to_response(context, **response_kwargs)
        html = render_to_string(
            self.fragment_template, context, request=self.request
        )
        return self._live_response({'html': html})


class IndexView(LiveViewMixin, tables.DataTableView):
    template_name = 'project/orbs/index.html'
    fragment_template = 'project/orbs/_list.html'
    table_class = orbs_tables.OrbsTable
    page_title = _('Orbs')

    orbs = None

    def get_data(self):
        try:
            self.orbs = client.orb_list(self.request)
        except Exception:
            if self.live:
                raise
            self.get_table().unavailable = True
            exceptions.handle(self.request, _('Unable to retrieve orbs.'))
            return []
        rows = [orb for orb in self.orbs if orb.status != 'DELETED']
        rows.sort(key=lambda orb: orb.created_at, reverse=True)
        rows.sort(key=lambda orb: ROW_ORDER.get(orb.status, len(ROW_ORDER)))
        return rows

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        if self.orbs is not None:
            context['overview'] = overview.summarize(
                self.orbs, timezone.localdate()
            )
        return context


class DetailView(LiveViewMixin, views.HorizonTemplateView):
    template_name = 'project/orbs/detail.html'
    fragment_template = 'project/orbs/_detail.html'
    page_title = _('Orb Details')

    def _get_orb(self):
        try:
            return client.orb_get(self.request, self.kwargs['orb_id'])
        except Exception:
            if self.live:
                raise
            exceptions.handle(
                self.request,
                _('Unable to retrieve details for orb "%s".')
                % self.kwargs['orb_id'],
                redirect=reverse('horizon:project:orbs:index'),
            )
            # Unreachable: with a redirect, handle() raises it.
            raise

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        orb = self._get_orb()
        context['orb'] = orb
        context['status_badge'] = orbs_tables.status_badge(orb.status)
        states = orbs_tables.step_states(orb.status)
        if states is not None:
            context['steps'] = [
                {
                    'label': orbs_tables.status_label(status),
                    'help': text,
                    'state': state,
                }
                for status, text, state in zip(
                    orbs_tables.STEPS, STEP_HELP, states
                )
            ]
        return context
