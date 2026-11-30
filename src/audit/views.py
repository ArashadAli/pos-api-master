from src import BaseView, api
from src.utils.methods import List, Fetch
from .resources import AuditLogResource


@api.register(url='/logs')
class AuditLogView(BaseView):
    api_methods = [List, Fetch]

    @classmethod
    def get_resource(cls):
        return AuditLogResource
