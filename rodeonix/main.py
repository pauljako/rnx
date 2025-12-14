import argparse
import json
import os
import subprocess
import tempfile

RODEO_BASEPATH = "/rodeo"
RODEO_OVERLAY_URL = "https://git.pauljako.de/rodeo/rodeo"
RODEO_OVERLAY_PATH = os.path.join(RODEO_BASEPATH, "rodeo-overlay", "rodeo-overlay")
RODEO_DEFAULT_OVERLAY_PATH = "/rodeo/configuration/included_overlays"
DEFAULT_EXECUTABLE = "/usr/bin/bash"
TEMPDIR_PREFIX = os.path.join(tempfile.gettempdir(), "rodeonix")
if not os.path.isdir(TEMPDIR_PREFIX):
    os.mkdir(TEMPDIR_PREFIX)


def setup_rodeonix():
    if os.geteuid() != 0:
        print("Error: This command must be run as root")
        return

    if os.path.exists(RODEO_BASEPATH) and os.path.isdir(RODEO_BASEPATH):
        print(
            f"Error: {RODEO_BASEPATH} already exists. This command should only be run once"
        )
        return

    try:
        os.mkdir(RODEO_BASEPATH)
        os.mkdir(os.path.join(RODEO_BASEPATH, "overlays"))
        os.mkdir(os.path.join(RODEO_BASEPATH, "rodeo-overlay"))
        os.mkdir(os.path.join(RODEO_BASEPATH, "configuration"))
        os.mkdir(os.path.join(RODEO_BASEPATH, "root"))
        os.mkdir(os.path.join(RODEO_BASEPATH, "root", "usr"))
        os.mkdir(os.path.join(RODEO_BASEPATH, "tmp"))
        os.mkdir(os.path.join(RODEO_BASEPATH, "tmp", "usr"))
    except Exception as e:
        print(f"Error: failed to create directories: {e}")
        return

    with open(
        os.path.join(RODEO_BASEPATH, "configuration", "managed_directories"), "w"
    ) as f:
        f.write("usr")

    true_file = os.path.join(RODEO_BASEPATH, "rodeo-overlay", "true")
    with open(true_file, "w") as f:
        f.write("""#!/bin/sh
        exit 0
        """)

    os.chmod(true_file, 0o755)

    try:
        os.chdir(os.path.join(RODEO_BASEPATH, "rodeo-overlay"))
        if (
            os.system(
                f"/run/current-system/sw/bin/git clone {RODEO_OVERLAY_URL} {os.path.join(RODEO_BASEPATH, 'rodeo-overlay', 'src')}"
            )
            != 0
        ):
            raise Exception(f"Failed to clone {RODEO_OVERLAY_URL}")

        os.chdir(os.path.join(RODEO_BASEPATH, "rodeo-overlay", "src"))
        if (
            os.system(
                f"CGO_ENABLED=0 /run/current-system/sw/bin/go build -o {RODEO_OVERLAY_PATH}"
            )
            != 0
        ):
            raise Exception(f"Failed to build {RODEO_OVERLAY_URL}")

    except Exception as e:
        print(f"Error: failed to compile rodeo-overlay: {e}")
        return

    print("rodeonix should be set up now. You may now start adding overlays.")


def enter_mount(
    mount_location: str | None, overlay_file: str, dirty: bool, command: str
):
    if os.geteuid() != 0:
        print("Error: This command must be run as root")
        return

    if mount_location is None:
        mount_location = tempfile.mkdtemp(dir=TEMPDIR_PREFIX)

    print(f"Info: Setting up a new overlay mount at {mount_location}")

    try:
        if (
            os.system(
                f"{RODEO_OVERLAY_PATH} shell '{mount_location}' '{overlay_file}' '/rodeo/rodeo-overlay/true'"
            )
            != 0
        ):
            raise Exception("Failed to mount the overlays")

        if (
            not dirty
            and os.system(
                f"/run/current-system/sw/bin/mount --bind /run {mount_location}/run"
            )
            != 0
        ):
            raise Exception("Failed to bind mount /run")

        if dirty:
            if (
                os.system(
                    f"/run/current-system/sw/bin/mount --rbind /run {mount_location}/run"
                )
                != 0
            ):
                raise Exception("Failed to recursively bind mount /run")

            if (
                os.system(
                    f"/run/current-system/sw/bin/mount --rbind /dev {mount_location}/dev"
                )
                != 0
            ):
                raise Exception("Failed to recursively bind mount /dev")

        if (
            os.system(
                f"/run/current-system/sw/bin/mount --bind {mount_location}/usr/lib {mount_location}/lib"
            )
            != 0
        ):
            raise Exception("Failed to bind mount /lib")

        if (
            os.system(
                f"/run/current-system/sw/bin/mount --bind {mount_location}/usr/lib64 {mount_location}/lib64"
            )
            != 0
        ):
            raise Exception("Failed to bind mount /lib64")

        ld_cache_file = tempfile.mkstemp(dir=TEMPDIR_PREFIX)[1]
        if (
            os.system(
                f"/run/current-system/sw/bin/mount --bind {ld_cache_file} {mount_location}/etc/ld.so.cache"
            )
            != 0
        ):
            raise Exception("Failed to bind mount the ld cache file")
        if (
            os.system(
                f"/run/current-system/sw/bin/mount --bind {ld_cache_file} {mount_location}/etc/ld.so.cache~"
            )
            != 0
        ):
            raise Exception("Failed to bind mount the ld cache file")

    except Exception as e:
        print(f"Failed to setup the mount point: {e}")
        return

    os.system(f"/run/current-system/sw/bin/chroot {mount_location} /usr/sbin/ldconfig")
    os.system(
        f"PS1='(rodeonix) \\u@\\h: \\w \\$ ' RODEONIX_LOCATION={mount_location} /run/current-system/sw/bin/chroot {mount_location} {command}"
    )


def parse_nix_packages(nix_packages: list) -> str | None:
    package_names: list["str"] = []

    for nix_package in nix_packages:
        if not os.path.isdir(nix_package):
            print(f"Warning Nix Package at {nix_package} does not exist")
            if (
                not os.system(
                    f"/run/current-system/sw/bin/nix-store --realise {nix_package}"
                )
                == 0
            ):
                continue

        package_name = os.path.basename(nix_package)
        print(package_name)
        if not os.path.isdir(os.path.join(RODEO_BASEPATH, "overlays", package_name)):
            os.mkdir(os.path.join(RODEO_BASEPATH, "overlays", package_name))
            os.symlink(
                nix_package,
                os.path.join(RODEO_BASEPATH, "overlays", package_name, "usr"),
            )

        package_names.append(package_name)

    return str.join("\n", package_names)


def parse_rodeo_pkg(rodeo_pkg_dict: dict) -> str | None:
    if os.geteuid() != 0:
        print("Error: This command must be run as root")
        return None

    if "packages" not in rodeo_pkg_dict:
        print("Error: rodeo-pkg packages not specified")
        return None

    rodeo_pkg_base_directory = tempfile.mkdtemp(dir=TEMPDIR_PREFIX)

    with open(os.path.join(rodeo_pkg_base_directory, "remotes.json"), "wt") as f:
        if "remotes" in rodeo_pkg_dict:
            json.dump(rodeo_pkg_dict["remotes"], f)
        else:
            json.dump([], f)

    with open(os.path.join(rodeo_pkg_base_directory, "activated.json"), "wt") as f:
        json.dump({}, f)

    package_text = str.join(" ", rodeo_pkg_dict["packages"])

    result = os.system(
        f"RODEO_PKG_BASE_DIRECTORY={rodeo_pkg_base_directory} /run/current-system/sw/bin/rodeo-pkg add {package_text}"
    )

    if result != 0:
        print(f"Error: rodeo-pkg returned status code {result}")
        return None

    return os.path.join(rodeo_pkg_base_directory, "overlay-configuration")


def develop_flake(mount_location: str | None, cmdline_command: str | None, flake: str):
    try:
        out = subprocess.check_output(
            ["/run/current-system/sw/bin/nix", "eval", "--json", flake]
        )
    except subprocess.CalledProcessError as e:
        print(f"Error: Failed to evaluate attribute '{flake}':\n{e.output.decode()}")
        return

    evaluated = json.loads(out)
    if "default" in evaluated:
        evaluated = evaluated["default"]

    if "dirty" in evaluated:
        dirty = evaluated["dirty"]
    else:
        dirty = False

    if cmdline_command is not None:
        command = cmdline_command
    elif "command" in evaluated:
        command = evaluated["command"]
    else:
        command = DEFAULT_EXECUTABLE

    overlay_text = ""

    if "overlays" in evaluated:
        overlays = evaluated["overlays"]

        for overlay in overlays:
            if not os.path.isdir(os.path.join(RODEO_BASEPATH, "overlays", overlay)):
                print(f"Error: Overlay {overlay} not found")
                return

        overlay_text = str.join("\n", overlays)

    if "rodeo-pkg" in evaluated:
        rodeo_pkg_overlay_path = parse_rodeo_pkg(evaluated["rodeo-pkg"])
        if rodeo_pkg_overlay_path is None:
            return

        overlay_text = overlay_text + "\n" + rodeo_pkg_overlay_path

    if "nix-packages" in evaluated:
        nix_packages_overlay_path = parse_nix_packages(evaluated["nix-packages"])
        if nix_packages_overlay_path is None:
            return

        overlay_text = overlay_text + "\n" + nix_packages_overlay_path

    with tempfile.NamedTemporaryFile(mode="wt", dir=TEMPDIR_PREFIX) as f:
        f.write(overlay_text)
        f.flush()
        enter_mount(mount_location, f.name, dirty, command)


def main():
    parser = argparse.ArgumentParser(
        prog="rodeonix", description="Overlay rodeo packages on top of NixOS"
    )

    subparsers = parser.add_subparsers(title="actions", dest="action")

    setup_parser = subparsers.add_parser(
        "setup", help="Setup rodeonix. This should only be run once"
    )

    enter_parser = subparsers.add_parser(
        "enter", help="Build a new overlay mount and enter it"
    )

    develop_parser = subparsers.add_parser(
        "develop", help="Build a new overlay mount from a flake and enter it"
    )

    develop_parser.add_argument(
        "--mount-location",
        help="The location to mount the overlay to. Default is a random directory in /tmp",
    )

    develop_parser.add_argument(
        "--command",
        "-c",
        help="The command to run inside the overlay mount. Will override the value of the flake",
    )

    develop_parser.add_argument("flake", help="The path to the flake")

    enter_parser.add_argument(
        "--mount-location",
        help=f"The location to mount the overlay to. Default is a random directory in {TEMPDIR_PREFIX}",
    )
    enter_parser.add_argument(
        "--overlay-file",
        "-f",
        help=f"The path of the overlay file to mount. Default is {RODEO_DEFAULT_OVERLAY_PATH}",
        default=RODEO_DEFAULT_OVERLAY_PATH,
    )
    enter_parser.add_argument(
        "--dirty",
        help="Recursively bind-mount virtual filesystems. This might fix some problems but makes it harder to remove the mountpoint afterwards",
        action="store_true",
    )
    enter_parser.add_argument(
        "--command",
        "-c",
        help=f"The command to run inside the overlay mount. Default is {DEFAULT_EXECUTABLE}",
        default=DEFAULT_EXECUTABLE,
    )

    args = parser.parse_args()

    if args.action == "setup":
        setup_rodeonix()
    elif args.action == "enter":
        enter_mount(args.mount_location, args.overlay_file, args.dirty, args.command)
    elif args.action == "develop":
        develop_flake(args.mount_location, args.command, args.flake)
    else:
        print("Error: a command must be specified. Use rodeonix --help for help.")


if __name__ == "__main__":
    main()
