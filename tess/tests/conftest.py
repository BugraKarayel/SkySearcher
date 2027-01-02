import os

import pytest

from skysearcher import native
from skysearcher.build import build


@pytest.fixture(scope="module")
def compiled(tmp_path_factory):
    """C++ kaynak kodunu geçici bir yere derler, kurulu çekirdeğe dokunmaz. Derleyici yoksa testler atlanır."""
    installed, target = native.LIBRARY, tmp_path_factory.mktemp("native") / native.LIBRARY.name
    try:
        build(target)
    except SystemExit as reason:
        if os.environ.get("SKYSEARCHER_NEEDS_CORE"):  # GitHub'da verilir: atlanan karşılaştırma başarı sayılmasın
            pytest.fail(str(reason))
        pytest.skip(str(reason))
    native.LIBRARY, native._loaded = target, None
    yield
    native.LIBRARY, native._loaded = installed, None
