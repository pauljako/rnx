package mount

import (
	"errors"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
	"strings"
	"syscall"
)

const PrecompiledGlibcPath string = "/rodeo/overlays/glibc-2.42.0"

func MountInNewNamespace(overlays []string) error {

	if stat, err := os.Stat(PrecompiledGlibcPath); err == nil && stat.IsDir() {
		// User has my glibc
	} else {
		return errors.New("Failed to find custom glibc at " + PrecompiledGlibcPath)
	}

	runtime.LockOSThread()

	if err := syscall.Unshare(syscall.CLONE_NEWNS); err != nil {
		return err
	}

	if err := syscall.Mount("", "/", "", syscall.MS_PRIVATE|syscall.MS_REC, ""); err != nil {
		return err
	}

	lowerDirText := strings.Join(overlays, ":")

	if err := syscall.Mount("overlay", "/usr", "overlay", 0, fmt.Sprintf("lowerdir=%v/usr:%v", PrecompiledGlibcPath, lowerDirText)); err != nil {
		return err
	}

	if err := syscall.Mount("/usr/lib64", "/lib64", "", syscall.MS_BIND, ""); err != nil {
		return err
	}

	return mountLdCache()
}

// This entire function is very hacky, but it does work!
func mountLdCache() error {

	const ldConfigBasePath string = "/run/rnx/ldconfig"

	if err := os.MkdirAll(ldConfigBasePath, 0700); err != nil {
		return err
	}

	if err := syscall.Mount(
		"tmpfs",
		ldConfigBasePath,
		"tmpfs",
		0,
		"size=64k",
	); err != nil {
		return err
	}

	cmd := exec.Command("/usr/sbin/ldconfig", "-C", filepath.Join(ldConfigBasePath, "cache"))
	cmd.Stderr = os.Stderr
	err := cmd.Run()
	if err != nil {
		return err
	}

	os.Create("/etc/ld.so.cache")

	if err := syscall.Mount(filepath.Join(ldConfigBasePath, "cache"), "/etc/ld.so.cache", "", syscall.MS_BIND, ""); err != nil {
		return err
	}

	return nil
}

func RunInsideNamespace(runCommand string) error {
	cmd := exec.Command("sh", "-c", runCommand)
	cmd.Env = append(cmd.Environ(), "RNX=1")
	cmd.Stdout = os.Stdout
	cmd.Stdin = os.Stdin
	cmd.Stderr = os.Stderr

	err := cmd.Run()
	return err
}
