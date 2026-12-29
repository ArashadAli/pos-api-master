import json
import os
from flask import jsonify, make_response
from flask_swagger_ui import get_swaggerui_blueprint

from .blue_prints import bp

SWAGGER_URL = '/api/docs'
OPENAPI_SPEC_URL = '/api/v1/openapi.json'

_SPEC_PATH = os.path.abspath(
    os.path.join(os.path.dirname(__file__), '..', '..', 'docs', 'openapi.json')
)

swaggerui_blueprint = get_swaggerui_blueprint(
    SWAGGER_URL,
    OPENAPI_SPEC_URL,
    config={
        'app_name': 'ODMS API Documentation',
        'persistAuthorization': True,
        'displayRequestDuration': True,
    },
)


@bp.route('/openapi.json', methods=['GET'])
def openapi_spec():
    with open(_SPEC_PATH, 'r', encoding='utf-8') as f:
        spec = json.load(f)
    return make_response(jsonify(spec), 200)
