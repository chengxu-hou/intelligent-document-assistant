from abc import ABC, abstractmethod


class BaseSkill(ABC):

    @abstractmethod
    def run(self, query):
        pass