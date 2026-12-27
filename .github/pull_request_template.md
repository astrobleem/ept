<!-- Adding or changing a recipe? Tick each item; the reasons are in the README:
     https://github.com/sammothxc/ept#recipe-checklist
     Not a recipe change? Delete this list. -->

### Recipe checklist

- [ ] The project has a license, in a license file, its README or its source (and so does anything `FETCH` downloads)
- [ ] `FILES` installs no license files
- [ ] `REPLACES` is only set where the package installs another package's or ELKS's files on purpose
- [ ] `BUILD` only builds the project's own source; anything else is in `FETCH`, pinned with its SHA-256
- [ ] Installed file names are 8.3
- [ ] Installs as few files as it needs (no READMEs or release notes)
- [ ] Documentation is a usage message or one man page, named after the command (`/lib/man1/ssh.1`) or, for a set of commands, after the package (`/lib/man1/picomem.1`)
- [ ] The package name is 8.3 (at most 8 characters, lowercase)
- [ ] `DESC` is at most 50 characters
- [ ] Stable builds: the version tag exists and builds with this recipe (or `STABLE=no`)
- [ ] Installed size: ___K
