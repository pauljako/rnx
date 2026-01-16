package mount

import (
	"fmt"
	"strings"
	"syscall"
)

func MountInNewNamespace(overlays []string) error {
	if err := syscall.Unshare(syscall.CLONE_NEWNS); err != nil {
		return err
	}

	if err := syscall.Mount("", "/", "", syscall.MS_PRIVATE|syscall.MS_REC, ""); err != nil {
		return err
	}

	lowerDirText := strings.Join(overlays, ":")

	if err := syscall.Mount("overlay", "/usr", "overlay", 0, fmt.Sprintf("lowerdir=%v", lowerDirText)); err != nil {
		return err
	}

	return nil
}
