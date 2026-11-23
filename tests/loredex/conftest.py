import pytest

from testflow.loredex import local_loredex


@pytest.fixture(scope="session")
def loredex_url(pytestconfig, tmp_path_factory):
    checkout = pytestconfig.getoption("--tf-loredex-checkout")
    if checkout is None:
        pytest.skip("Execute o perfil LoreDex com --suite loredex --checkout.")
    with local_loredex(checkout, tmp_path_factory.mktemp("loredex")) as base_url:
        yield base_url
