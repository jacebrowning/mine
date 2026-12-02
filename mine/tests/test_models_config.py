from unittest.mock import Mock, patch

import pytest

from mine.models import Application, Computer, ProgramConfig
from mine.models.config import parse_version


@patch("uuid.getnode", Mock(return_value=0))
@patch("socket.gethostname", Mock(return_value="Sample.local"))
class TestProgramConfig:
    """Unit tests for the program configuration class."""

    config = ProgramConfig(
        applications=[Application("iTunes"), Application("HipChat")],
        computers=[
            Computer("abc", "s1", "1:1", "abc.local"),
            Computer("def", "s2", "2:2", "def.local"),
            Computer("My iMac", "s3", "3:3", "imac.local"),
            Computer("My Mac", "s4", "4:4", "mac.local"),
        ],
    )

    def test_init(self):
        """Verify a new program configuration is blank."""
        config = ProgramConfig()
        assert not config.applications
        assert not config.computers

    def test_get_application(self):
        """Verify an application can be found in a list."""
        app = self.config.get_application("itunes")
        assert "iTunes" == app.name

    def test_get_application_missing(self):
        """Verify an invalid names raise an assertion."""
        with pytest.raises(AssertionError):
            self.config.get_application("fake")

    def test_get_computer(self):
        """Verify a computer can be found in a list."""
        computer = self.config.get_computer("ABC")
        assert "abc" == computer.name

    def test_get_computer_missing(self):
        """Verify an invalid names raise an assertion."""
        with pytest.raises(AssertionError):
            self.config.get_computer("fake")

    def test_match_computer(self):
        """Verify a similar computer can be found."""
        computer = self.config.match_computer("AB")
        assert "abc" == computer.name

    def test_match_computer_partial(self):
        """Verify an exact match is preferred over partial."""
        computer = self.config.match_computer("mac")
        assert "My Mac" == computer.name

    def test_generate_name(self):
        """Verify a computer name is generated correctly."""
        config = ProgramConfig()
        computer = Computer("", hostname="Jaces-iMac.local")
        name = config.generate_computer_name(computer)
        assert "jaces-imac" == name

    def test_generate_name_duplicates(self):
        """Verify a computer name is generated correctly with duplicates."""
        config = ProgramConfig(computers=[Computer("jaces-imac")])
        computer = Computer("", "s", hostname="Jaces-iMac.local")
        name = config.generate_computer_name(computer)
        assert "jaces-imac-2" == name

    def test_get_current_computer_by_matching_address(self):
        config = ProgramConfig(
            computers=[Computer("abc", "s", "00:00:00:00:00:00", "foobar")]
        )
        computer = config.get_current_computer()
        assert "abc" == computer.name

    def test_get_current_computer_by_matching_hostname(self):
        config = ProgramConfig(computers=[Computer("abc", "s", "a:", "Sample.local")])
        computer = config.get_current_computer()
        assert "abc" == computer.name


class TestParseVersion:
    """Unit tests for converting version labels into comparable tuples."""

    def test_with_prefix(self):
        """Verify a 'v' prefixed label is parsed."""
        assert (4, 3) == parse_version("v4.3")

    def test_without_prefix(self):
        """Verify a bare version number is parsed."""
        assert (4, 2, 3) == parse_version("4.2.3")

    def test_numeric_comparison(self):
        """Verify versions compare numerically, not as strings."""
        newer = parse_version("v4.10")
        older = parse_version("v4.9")
        assert newer is not None and older is not None
        assert newer > older

    def test_invalid_labels(self):
        """Verify unknown or malformed labels are ignored."""
        assert parse_version(None) is None
        assert parse_version("") is None
        assert parse_version("(local)") is None
        assert parse_version("v4.x") is None
        assert parse_version("v4..3") is None


class TestFindNewerVersion:
    """Unit tests for detecting newer versions listed in the configuration."""

    @staticmethod
    def _config(*labels):
        computers = []
        for index, label in enumerate(labels):
            computer = Computer(f"computer{index}", f"s{index}", f"{index}:0", "host")
            computer.mine = label
            computers.append(computer)
        return ProgramConfig(computers=computers)

    def test_none_when_all_match(self):
        """Verify nothing is reported when no computer is newer."""
        config = self._config("v4.3", "v4.3")
        assert config.find_newer_version("v4.3") is None

    def test_none_when_only_older(self):
        """Verify older versions on other computers are ignored."""
        config = self._config("v4.2.3", "v4.2.2")
        assert config.find_newer_version("v4.3") is None

    def test_detects_newer(self):
        """Verify a newer version listed by any computer is reported."""
        config = self._config("v4.2.3", "v4.4")
        assert config.find_newer_version("v4.3") == "v4.4"

    def test_returns_newest(self):
        """Verify the newest of several newer versions is reported."""
        config = self._config("v4.4", "v4.10", "v4.5")
        assert config.find_newer_version("v4.3") == "v4.10"

    def test_ignores_unknown_labels(self):
        """Verify unparseable labels never trigger a newer result."""
        config = self._config("(local)", "", "v4.3")
        assert config.find_newer_version("v4.3") is None

    def test_ignores_unknown_current(self):
        """Verify a dev build never reports newer versions."""
        config = self._config("v9.0")
        assert config.find_newer_version("(local)") is None
