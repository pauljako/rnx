package nix

import (
	"encoding/json"
	"errors"
	"os"
	"os/exec"
)

func ParseFlake(flakePath string, runCommand string) ([]string, string, error) {
	command := exec.Command("/run/current-system/sw/bin/nix", "eval", "--json", flakePath)
	command.Stderr = os.Stderr
	output, err := command.Output()
	if err != nil {
		return nil, "", err
	}

	var parsedFlake map[string]any
	err = json.Unmarshal(output, &parsedFlake)
	if err != nil {
		return nil, "", err
	}

	defaultOverlayConfiguration, exists := parsedFlake["default"]
	if exists {
		parsedFlake = defaultOverlayConfiguration.(map[string]any)
	}

	flakeRunCommand, exists := parsedFlake["command"]
	if exists {
		runCommand = flakeRunCommand.(string)
	} else if runCommand == "" {
		runCommand = "/usr/bin/bash"
	}

	nixPackages, exists := parsedFlake["nix-packages"]
	if !exists {
		return nil, "", errors.New("Flake does not specify nix-packages")
	}

	// I don't like this, but it appears to be the best way to cast. Yes, I am procastinating of unmarshaling into a struct

	rawPackages := nixPackages.([]any)

	packageStrings := make([]string, len(rawPackages))
	for i, v := range rawPackages {
		packageStrings[i] = v.(string)
	}

	return packageStrings, runCommand, nil

}
