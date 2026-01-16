package main

import (
	"flag"
	"fmt"
	"os"
	"os/exec"

	"git.pauljako.de/rodeo/rnx/mount"
	"git.pauljako.de/rodeo/rnx/nix"
)

func main() {

	var runCommand string
	var flakePath string

	flag.StringVar(&flakePath, "f", "", "The path to the Flake.")
	flag.StringVar(&runCommand, "c", "", "The command to run. If unspecified, the value in the Flake or bash will be used.")

	flag.Parse()

	if flakePath == "" {
		fail("The Flake path (-f) is required")
	}

	packages, runCommand, err := nix.ParseFlake(flakePath, runCommand)
	if err != nil {
		fail(err.Error())
	}

	err = nix.RealisePaths(packages)
	if err != nil {
		fail(err.Error())
	}

	fmt.Println(packages)
	fmt.Println(runCommand)

	err = mount.MountInNewNamespace(packages)
	if err != nil {
		fail(err.Error())
	}

	cmd := exec.Command("sh", "-c", runCommand)
	cmd.Stdout = os.Stdout
	cmd.Stdin = os.Stdin
	cmd.Stderr = os.Stderr

	err = cmd.Run()
	if err != nil {
		fail(err.Error())
	}

}

func fail(reason string) {
	fmt.Printf("An Error occurred: %v\n", reason)
	os.Exit(1)
}
