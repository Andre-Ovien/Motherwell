import httpx
import jwt
import pytest

from video import provider


@pytest.mark.parametrize("enabled", [True, False])
@pytest.mark.parametrize("already_deleted", [True, False])
def test_delete_uses_required_room_create_grant_even_during_cleanup(
    settings, monkeypatch, enabled, already_deleted
):
    settings.VIDEO_ENABLED = enabled
    calls = []
    real_client = httpx.Client

    def respond(request):
        claims = jwt.decode(
            request.headers["Authorization"].removeprefix("Bearer "),
            settings.LIVEKIT_API_SECRET,
            algorithms=["HS256"],
            issuer=settings.LIVEKIT_API_KEY,
        )
        assert request.url.path == "/twirp/livekit.RoomService/DeleteRoom"
        assert claims["video"]["roomCreate"] is True
        for grant in ["roomAdmin", "roomJoin", "roomRecord", "canPublish", "canSubscribe"]:
            assert claims["video"].get(grant, False) is False
        assert claims["exp"] - claims["nbf"] <= 30
        calls.append(request)
        if already_deleted:
            return httpx.Response(404, json={"code": "not_found", "msg": "Synthetic room absent"})
        return httpx.Response(200, json={})

    def client(**kwargs):
        assert kwargs["verify"] is True
        assert kwargs["trust_env"] is False
        assert kwargs["follow_redirects"] is False
        return real_client(transport=httpx.MockTransport(respond), **kwargs)

    monkeypatch.setattr(provider.httpx, "Client", client)
    assert provider.LiveKitCloudProvider().delete("mw_synthetic_delete") == {}
    assert len(calls) == 1


@pytest.mark.parametrize("failure", [None, "redirect", "oversized", "invalid", "timeout"])
def test_regional_hint_trusts_only_the_configured_project(settings, monkeypatch, failure):
    real_client = httpx.Client
    seen = []

    def lookup(request):
        assert str(request.url) == "https://synthetic.livekit.cloud/settings/regions"
        claims = jwt.decode(
            request.headers["authorization"].removeprefix("Bearer "),
            settings.LIVEKIT_API_SECRET,
            algorithms=["HS256"],
            issuer=settings.LIVEKIT_API_KEY,
        )
        assert claims["sub"] == "region-discovery"
        assert not any(claims["video"].values())
        seen.append(request.url.host)
        if failure == "redirect":
            return httpx.Response(302, headers={"location": "https://outside.invalid"})
        if failure == "oversized":
            return httpx.Response(200, content=b"x" * 17000)
        if failure == "timeout":
            raise httpx.ReadTimeout("test timeout")
        bad = [
            "https://another.edge.production.livekit.cloud",
            "http://synthetic.edge.production.livekit.cloud",
            "https://synthetic.edge.production.livekit.cloud:8443",
            "https://synthetic.edge.production.livekit.cloud/x",
            "https://synthetic.edge.production.livekit.cloud.bad.test",
            "https://x@synthetic.edge.production.livekit.cloud",
            "https://synthetic.edge.production.livekit.cloud?x=1",
        ]
        if failure is None:
            bad.append("https://synthetic.edge-one.production.livekit.cloud/")
        return httpx.Response(200, json={"regions": [{"url": url} for url in bad]})

    def client(**kwargs):
        assert kwargs["verify"] and not kwargs["follow_redirects"] and not kwargs["trust_env"]
        return real_client(transport=httpx.MockTransport(lookup), **kwargs)

    monkeypatch.setattr(provider.httpx, "Client", client)
    hint = provider.audio_regional_url()
    assert hint == (
        "wss://synthetic.edge-one.production.livekit.cloud" if failure is None else None
    )
    assert seen == ["synthetic.livekit.cloud"]


def test_macos_web_worker_runs_dns_in_a_fresh_process(settings, monkeypatch):
    import subprocess

    def run(argv, **kwargs):
        assert argv[0] == "/usr/bin/curl" and argv[1] == "--disable"
        assert argv[-1] == "https://synthetic.livekit.cloud/settings/regions"
        assert "--location" not in argv and "--insecure" not in argv
        assert all("Bearer" not in arg for arg in argv)
        assert kwargs["input"].startswith(b"Authorization: Bearer ")
        assert kwargs["timeout"] == 3
        return subprocess.CompletedProcess(
            argv,
            0,
            stdout=b'{"regions":[{"url":"https://synthetic.test.production.livekit.cloud/"}]}\n200',
        )

    monkeypatch.setattr(provider.subprocess, "run", run)
    assert (
        provider.audio_regional_url(mac_web_worker=True)
        == "wss://synthetic.test.production.livekit.cloud"
    )
