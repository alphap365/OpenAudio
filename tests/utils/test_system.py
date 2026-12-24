import socket

from openaudio.utils import system


def test_check_internet_connection_does_not_change_the_global_socket_timeout(
    monkeypatch,
):
    def offline(*args, **kwargs):
        raise OSError("offline")

    monkeypatch.setattr(system.socket, "create_connection", offline)
    monkeypatch.setattr(system.urllib.request, "urlopen", offline)

    before = socket.getdefaulttimeout()

    assert system.check_internet_connection(timeout=0.01) is False
    assert socket.getdefaulttimeout() == before
