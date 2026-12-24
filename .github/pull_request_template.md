<!-- Adding or changing a recipe? Tick each item; the reasons are in the README:
     https://github.com/sammothxc/ept#recipe-checklist
     Not a recipe change? Delete this list. -->

### Recipe checklist

- [ ] The project's repository has a license (and so does anything `FETCH` downloads)
- [ ] `FILES` installs no license files
- [ ] `REPLACES` is only set where the package installs another package's or ELKS's files on purpose
- [ ] `BUILD` only builds the project's own source; anything else is in `FETCH`, pinned with its SHA-256
- [ ] Installed file names are 8.3
- [ ] `DESC` is at most 90 characters
- [ ] Stable builds: the version tag exists and builds with this recipe (or `STABLE=no`)
- [ ] Installed size: ___K
