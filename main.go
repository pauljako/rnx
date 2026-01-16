package main

import (
	"flag"
	"fmt"
	"os"

	"git.pauljako.de/rodeo/rnx/nix"
)

func main() {

	var runCommand string
	var flakePath string

	flag.StringVar(&flakePath, "f", "", "The path to the Flake.")
	flag.StringVar(&runCommand, "c", "", "The command to run. If unspecified, the value in the Flake or /usr/bin/bash will be used.")

	flag.Parse()

	if flakePath == "" {
		fail("The Flake path (-f) is required")
	}

	packages, runCommand, err := nix.ParseFlake(flakePath, runCommand)
	if err != nil {
		fail(err.Error())
	}

	fmt.Println(packages)
	fmt.Println(runCommand)

}

func fail(reason string) {
	fmt.Printf("An Error occurred: %v\n", reason)
	os.Exit(1)
}
