from flask_restx import Namespace

from app.api.mineshare.resources.mineshare_mine_list_resource import MineshareMineListResource

api = Namespace('mineshare', description='Core mine data shared with external systems')

api.add_resource(MineshareMineListResource, '/mines')
