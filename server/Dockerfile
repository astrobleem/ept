# ept builder: ia16-elf-gcc cross toolchain + scripts that build packages
# from git and publish them into the repository volume.
# Build context is the top of the ept source tree (see compose.yaml).
# The same image runs the builder and, started by it, the throwaway sandboxes
# that each build runs in (see sandbox() in build.sh).

FROM ubuntu:24.04

ENV DEBIAN_FRONTEND=noninteractive

# Cross toolchain from the gcc-ia16 PPA, plus what ELKS needs to build its libc
RUN apt-get update \
 && apt-get install -y --no-install-recommends software-properties-common gpg-agent \
 && add-apt-repository -y ppa:tkchia/build-ia16 \
 && apt-get update \
 && apt-get install -y --no-install-recommends \
        gcc-ia16-elf binutils-ia16-elf \
        git make gcc libc6-dev bison flex ca-certificates \
        libncurses-dev xxd bc bzip2 m4 patch \
        curl xz-utils python3 \
 && rm -rf /var/lib/apt/lists/*

# Open Watcom v2, for packages that need the large memory model (MicroPython).
# This is the project's rolling snapshot; the Windows/DOS/OS2-hosted tools are dropped.
# It is replaced daily, so a download can fail while that happens: curl retries,
# and the image build fails rather than end up without owcc (and be cached so).
ENV WATCOM=/opt/watcom
RUN mkdir -p $WATCOM \
 && curl -fsSL --retry 5 --retry-delay 60 --retry-all-errors -o /tmp/ow.tar.xz \
        https://github.com/open-watcom/open-watcom-v2/releases/download/Current-build/ow-snapshot.tar.xz \
 && tar -xJf /tmp/ow.tar.xz -C $WATCOM \
 && rm -f /tmp/ow.tar.xz \
 && rm -rf $WATCOM/binnt $WATCOM/binnt64 $WATCOM/binp $WATCOM/binw \
 && test -x $WATCOM/binl64/owcc

# NASM, for packages with assembly for Open Watcom (Doom). Its own layer, so
# that adding it does not fetch a new Open Watcom.
RUN apt-get update \
 && apt-get install -y --no-install-recommends nasm \
 && rm -rf /var/lib/apt/lists/*

# Docker's command line client, which the builder starts the sandboxes with.
# Ubuntu only packages it together with the daemon, so it comes from Docker's
# repository; the key is checked against Docker's published fingerprint.
RUN install -m 0755 -d /etc/apt/keyrings \
 && curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc \
 && gpg --show-keys --with-colons /etc/apt/keyrings/docker.asc \
    | grep -q '^fpr:::::::::9DC858229FC7DD38854AE2D88D81803C0EBFCD88:' \
 && echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo $VERSION_CODENAME) stable" \
    > /etc/apt/sources.list.d/docker.list \
 && apt-get update \
 && apt-get install -y --no-install-recommends docker-ce-cli \
 && rm -rf /var/lib/apt/lists/*

# Builds link against an ELKS libc built from the current ELKS tree; ept-build
# keeps it in $WORK/toolchain and shows it to the sandboxes as /usr/ia16-elf.
COPY server/build.sh /usr/local/bin/ept-build
COPY server/eptrepo /usr/local/bin/eptrepo
RUN chmod +x /usr/local/bin/ept-build /usr/local/bin/eptrepo

# where builds see the ELKS tree; recipes refer to it as $ELKS
ENV ELKS=/elks
CMD ["ept-build", "loop"]
