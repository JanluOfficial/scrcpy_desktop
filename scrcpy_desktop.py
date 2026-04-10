import subprocess
import sys
import time
import argparse
import signal
import re

# Configuration
TITLE_MIRROR = "Android Screen Mirroring"
TITLE_DESKTOP = "Android Second Screen"
DEFAULT_DESK_SETTING = "1920x1080/180"

class ScrcpyManager:
    def __init__(self, args):
        self.args = args
        self.desktop_mode = args.desktop
        self.fullscreen = args.f or args.fullscreen
        self.no_uhid_mouse = args.no_uhid_mouse
        self.params = []
        self.title = TITLE_DESKTOP if self.desktop_mode else TITLE_MIRROR

    def run_command(self, cmd, capture_output=True):
        """Helper to run shell commands."""
        try:
            result = subprocess.run(cmd, capture_output=capture_output, text=True, shell=True)
            return result
        except FileNotFoundError:
            return None

    def get_display_ids(self):
        """Retrieves current active display IDs from the device."""
        output = self.run_command("adb shell dumpsys display").stdout
        # Matches 'mDisplayId=1' or similar patterns
        ids = re.findall(r"mDisplayId=(\d+)", output)
        return set(ids)

    def cleanup(self, signum=None, frame=None):
        """Removes virtual displays on exit."""
        if self.desktop_mode:
            print("\nCleaning up...")
            print("Removing the virtual display...")
            self.run_command("adb shell settings put global overlay_display_devices none")
            print("Virtual display removed.")
        sys.exit(0)

    def check_requirements(self):
        """Ensures adb and scrcpy are installed."""
        if not self.run_command("adb version"):
            print("Error: adb is not installed or not in PATH.")
            sys.exit(1)
        
        if not self.run_command("scrcpy --version"):
            print("Error: scrcpy is not installed or not in PATH.")
            sys.exit(1)

        # Check for connected devices
        devices = self.run_command("adb devices").stdout
        if "device\n" not in devices:
            print("Error: No Android device connected.")
            sys.exit(1)

    def start(self):
        self.check_requirements()

        # Handle Audio param
        if self.args.no_audio:
            self.params.append("--no-audio")

        if self.desktop_mode:
            if not self.no_uhid_mouse:
                self.params.append("--mouse=uhid")
            initial_ids = self.get_display_ids()

            print(f"Creating virtual display: {self.args.desktop_config}...")
            self.run_command(f"adb shell settings put global overlay_display_devices {self.args.desktop_config}")
            
            # Wait for Android to register the new display
            time.sleep(2)
            
            new_ids = self.get_display_ids()
            diff = new_ids - initial_ids

            if not diff:
                print("Failed to detect the new display ID.")
                self.cleanup()
            else:
                display_id = list(diff)[0]
                print(f"Detected secondary display ID: {display_id}")
                self.params.extend(["--display-id", display_id])

        if self.fullscreen:
            self.params.append("-f")

        # Construct final scrcpy command
        cmd = [
            "scrcpy",
            "-b", "4M",
            "--keyboard=uhid",
            "--window-title", self.title,
            "--max-fps", "60"
        ] + self.params

        print(f"Starting scrcpy: {' '.join(cmd)}")
        if self.desktop_mode:
            print("Note: To unlock the mouse, press the Windows key (SUPER).")
        
        try:
            subprocess.run(cmd)
        finally:
            self.cleanup()

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Android Screen Mirroring (and Second Display)")
    parser.add_argument("--no-audio", action="store_true", help="Disable audio streaming")
    parser.add_argument("--desktop", action="store_true", help="Enable UHID mouse and virtual display")
    parser.add_argument("--desktop-config", default=DEFAULT_DESK_SETTING, help="Virtual display config (WxH/DPI)")
    parser.add_argument("-f", action="store_true", help="Enable Fullscreen")
    parser.add_argument("--fullscreen", action="store_true", help="Enable Fullscreen")
    parser.add_argument("--no-uhid-mouse", action="store_true", help="Disables UHID mouse in Desktop Mode") 


    args = parser.parse_args()
    manager = ScrcpyManager(args)

    # Handle Ctrl+C cleanup
    signal.signal(signal.SIGINT, manager.cleanup)
    signal.signal(signal.SIGTERM, manager.cleanup)

    manager.start()
