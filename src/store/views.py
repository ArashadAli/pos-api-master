from flask import jsonify, make_response, request
from flask_security import auth_token_required

from src import BaseView, AssociationView, api, bp
from src.utils.methods import List, Fetch, Create, Update
from src.utils.security import active_tenant_required
from .resources import StoreResource, UserStoreResource
from .task import search_address_suggestions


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


@bp.route('/store/address-suggestions', methods=['GET'])
@auth_token_required
@active_tenant_required
def store_address_suggestions():
    query = request.args.get('q', '')
    data = search_address_suggestions(query)
    return make_response(jsonify({'success': True, 'data': data}), 200)
