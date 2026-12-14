from src import BaseView, AssociationView, api
from src.utils.methods import List, Fetch, Create, Update
from .resources import StoreResource, UserStoreResource


@api.register()
class StoreView(BaseView):
    api_methods = [List, Fetch, Create, Update]

    @classmethod
    def get_resource(cls):
        return StoreResource


@api.register()
class UserStoreAssociationView(AssociationView):

    @classmethod
    def get_resource(cls):
        return UserStoreResource
