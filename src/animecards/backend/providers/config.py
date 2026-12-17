from dishka import Provider, Scope, provide

from animecards.backend.config_reader import Config, config
from animecards.backend.services.gachaservice import GACHA_CONFIG, GachaConfig


class ConfigProvider(Provider):
    @provide(scope=Scope.APP)
    def get_config(self) -> Config:
        return config

    @provide(scope=Scope.APP)
    def get_gacha_config(self) -> GachaConfig:
        return GACHA_CONFIG
