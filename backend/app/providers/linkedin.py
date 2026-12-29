import os
import re
from urllib.parse import urlencode, urlsplit
import httpx
from .base import SocialProvider

class ProviderError(Exception): pass

class LinkedInProvider(SocialProvider):
    def __init__(self):
        self.client_id = os.getenv("LINKEDIN_CLIENT_ID", "")
        self.client_secret = os.getenv("LINKEDIN_CLIENT_SECRET", "")
        self.redirect_uri = os.getenv("LINKEDIN_REDIRECT_URI", "https://relay404.test/api/linkedin/callback")
        self.version = os.getenv("LINKEDIN_API_VERSION", "202611")

    def configured(self):
        return bool(self.client_id and self.client_secret and re.fullmatch(r"[0-9]{6}", self.version) and self.redirect_uri.startswith("https://"))

    def authorization_url(self, state: str) -> str:
        return "https://www.linkedin.com/oauth/v2/authorization?" + urlencode({"response_type":"code", "client_id":self.client_id, "redirect_uri":self.redirect_uri, "state":state, "scope":"openid profile w_member_social"})

    def exchange_code(self, code: str) -> dict:
        try:
            with httpx.Client(timeout=15, follow_redirects=False) as client:
                response = client.post("https://www.linkedin.com/oauth/v2/accessToken", data={"grant_type":"authorization_code", "code":code, "redirect_uri":self.redirect_uri, "client_id":self.client_id, "client_secret":self.client_secret})
                response.raise_for_status()
                token_data = response.json()
                token = token_data["access_token"]
                expires = int(token_data["expires_in"])
                if not isinstance(token, str) or not token or expires <= 0: raise ValueError()
                profile = client.get("https://api.linkedin.com/v2/userinfo", headers={"Authorization":f"Bearer {token}"})
                profile.raise_for_status()
                identity = profile.json()
                member_id = identity["sub"]
                if not isinstance(member_id,str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,255}",member_id): raise ValueError()
                name = str(identity.get("name") or "Compte LinkedIn")[:255]
                return {"token":token,"expires_in":expires,"member_id":member_id,"name":name}
        except (httpx.HTTPError, ValueError, KeyError, TypeError):
            raise ProviderError("Connexion LinkedIn impossible") from None

    def upload_image(self, token: str, member_id: str, data: bytes, mime_type: str) -> str:
        try:
            headers={"Authorization":f"Bearer {token}","Linkedin-Version":self.version,"X-Restli-Protocol-Version":"2.0.0"}
            with httpx.Client(timeout=30, follow_redirects=False) as client:
                r=client.post("https://api.linkedin.com/rest/images?action=initializeUpload",headers=headers,json={"initializeUploadRequest":{"owner":f"urn:li:person:{member_id}"}})
                r.raise_for_status(); result=r.json()["value"]; upload_url=result["uploadUrl"]; urn=result["image"]
                parsed=urlsplit(upload_url)
                if parsed.scheme != "https" or parsed.hostname not in {"www.linkedin.com", "api.linkedin.com"} or parsed.port not in (None,443) or parsed.username or parsed.password: raise ValueError()
                if not isinstance(urn,str) or not re.fullmatch(r"urn:li:image:[A-Za-z0-9_-]+",urn): raise ValueError()
                r=client.put(upload_url,headers={"Authorization":f"Bearer {token}","Content-Type":mime_type},content=data)
                r.raise_for_status()
                if r.status_code not in (200,201,204): raise ValueError()
                return urn
        except (httpx.HTTPError, ValueError, KeyError, TypeError):
            raise ProviderError("Transfert de l’image impossible") from None

    def publish(self, token: str, member_id: str, content: str, image_urn: str | None = None) -> str:
        body = {"author":f"urn:li:person:{member_id}","commentary":content,"visibility":"PUBLIC",
            "distribution":{"feedDistribution":"MAIN_FEED","targetEntities":[],"thirdPartyDistributionChannels":[]},
            "lifecycleState":"PUBLISHED","isReshareDisabledByAuthor":False}
        if image_urn: body["content"]={"media":{"id":image_urn}}
        headers={"Authorization":f"Bearer {token}","Linkedin-Version":self.version,"X-Restli-Protocol-Version":"2.0.0"}
        try:
            with httpx.Client(timeout=30,follow_redirects=False) as client:
                response=client.post("https://api.linkedin.com/rest/posts",headers=headers,json=body)
            identifier=response.headers.get("x-restli-id", "")
            if response.status_code != 201 or not re.fullmatch(r"urn:li:(?:share|ugcPost):[A-Za-z0-9_-]+",identifier):
                raise ProviderError("Résultat LinkedIn incertain")
            return identifier
        except (httpx.HTTPError, ValueError):
            raise ProviderError("Résultat LinkedIn incertain") from None
