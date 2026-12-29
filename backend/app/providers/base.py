from abc import ABC, abstractmethod

class SocialProvider(ABC):
    @abstractmethod
    def exchange_code(self, code: str) -> dict: ...

    @abstractmethod
    def upload_image(self, token: str, member_id: str, data: bytes, mime_type: str) -> str: ...

    @abstractmethod
    def publish(self, token: str, member_id: str, content: str, image_urn: str | None = None) -> str: ...
