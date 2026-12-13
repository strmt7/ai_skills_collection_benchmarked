FROM docker.io/zhangyiiiiii/swe-skills-bench-ruby@sha256:fa5497839a3891571a70a5b8eb22ce510bf1932d801a4086fef78eb02c4406f5
USER 0:0
LABEL org.ai-skills-benchmarked.ubuntu-build-lock=0ed61f8dc860a2e3eb8466507d6415bc297740d9b8796197ea1d5cc32fcc6332
RUN --network=none --mount=type=bind,source=packages,target=/mnt/packages,readonly \
    test "$(sha256sum /var/lib/dpkg/status | cut -d ' ' -f1)" = "98558e9a62ec348aa54b2e614fe9d058ef6c463d53e2b99110f612e7ce7452fe" \
    && cd /mnt/packages \
    && sha256sum --strict --check packages.sha256 \
    && install -d /tmp/locked-apt/empty \
    && touch /tmp/locked-apt/sources.list \
    && DEBIAN_FRONTEND=noninteractive apt-get --yes --no-install-recommends \
         -o Dir::Etc::sourcelist=/tmp/locked-apt/sources.list -o Dir::Etc::sourceparts=/tmp/locked-apt/empty install /mnt/packages/*.deb \
    && apt-get check \
    && install -d -m 0755 /opt/gitlab-build/bin \
    && ln -s /usr/bin/rustc-1.97 /opt/gitlab-build/bin/rustc \
    && ln -s /usr/bin/cargo-1.97 /opt/gitlab-build/bin/cargo
ENV PATH="/opt/gitlab-build/bin:$PATH"
USER dev
