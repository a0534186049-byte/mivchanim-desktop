from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class InstallerUpgradeContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.installer = (ROOT / "build" / "installer.iss").read_text(encoding="utf-8")
        cls.app_source = (ROOT / "app.py").read_text(encoding="utf-8")

    def test_application_identity_remains_stable(self):
        self.assertIn(
            "AppId={{A2E9E3D7-6BA1-4E94-9F8B-1C3D6E7A4B52}",
            self.installer,
        )

    def test_upgrade_reuses_previous_installation(self):
        self.assertIn("UsePreviousAppDir=yes", self.installer)
        self.assertIn("DisableDirPage=auto", self.installer)
        self.assertIn("Uninstallable=yes", self.installer)
        self.assertIn(r"DefaultDirName={localappdata}\Programs\Mivchanim", self.installer)

    def test_installed_program_files_are_replaced(self):
        self.assertIn(
            r'Source: "..\dist\Mivchanim\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs',
            self.installer,
        )

    def test_user_settings_are_stored_outside_the_install_folder(self):
        settings_function_start = self.app_source.index("def settings_path()")
        settings_function_end = self.app_source.index("\n\ndef load_settings()", settings_function_start)
        settings_function = self.app_source[settings_function_start:settings_function_end]
        self.assertIn('os.environ.get("APPDATA")', settings_function)
        self.assertIn('"settings.json"', settings_function)


if __name__ == "__main__":
    unittest.main()
