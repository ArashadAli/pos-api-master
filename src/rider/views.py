from src import BaseView, AssociationView, api
from src.utils.methods import List, Fetch, Create, Update
from .resources import RiderResource, RiderStoreResource


@api.register()
class RiderView(BaseView):
    api_methods = [List, Fetch, Create, Update]

    @classmethod
    def get_resource(cls):
        return RiderResource


@api.register()
class RiderStoreAssociationView(AssociationView):

    @classmethod
    def get_resource(cls):
        return RiderStoreResource
