from flask import request, jsonify, make_response
from flask_security import auth_token_required, current_user, roles_accepted

from src import BaseView, api, bp
from src.utils.methods import List, Fetch, Create, Update
from src.utils.security import active_tenant_required, has_permission
from .resources import CompanyResource
from .task import get_company_stats, get_company_dashboard_stats


@api.register(url='/companies')
class CompanyView(BaseView):
    api_methods = [List, Fetch, Create, Update]

    @classmethod
    def get_resource(cls):
        return CompanyResource


@bp.route('/companies/stats', methods=['GET'])
@auth_token_required
@active_tenant_required
@roles_accepted('super_admin')
def company_stats():
    data = get_company_stats(request.args.get('year'))
    return make_response(jsonify({'success': True, 'data': data}), 200)


@bp.route('/dashboard/stats', methods=['GET'])
@auth_token_required
@active_tenant_required
def company_dashboard_stats():
    if not has_permission('view_dashboard'):
        return make_response(jsonify({'error': True, 'message': 'Forbidden'}), 403)
    data = get_company_dashboard_stats(current_user)
    return make_response(jsonify({'success': True, 'data': data}), 200)




