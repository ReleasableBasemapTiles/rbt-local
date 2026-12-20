# Installing on Linux

The automated [`deploy.sh --init`](../../deploy.sh) step (see the [Quickstart](../../README.md#quickstart) in the main README) installs everything below for you -- apt on Ubuntu/Debian, dnf on Fedora/RHEL, whichever your distribution's `/etc/os-release` identifies. This page is the manual, step-by-step equivalent.

Run the block below that matches your distribution family to install the required software, then run the shared steps that follow on any distribution.

## Fedora/RHEL/CentOS

```bash
# Download and install AWS CLI v2 for this machine's architecture
# (x86_64 or aarch64)
sudo dnf install unzip -y;
curl -fsSL "https://awscli.amazonaws.com/awscli-exe-linux-$(uname -m).zip" -o "awscliv2.zip" && \
    unzip -qo awscliv2.zip && \
    sudo ./aws/install --update && \
    rm -rf aws awscliv2.zip

# Remove old Docker versions (if any exist)
sudo dnf remove docker docker-client \
    docker-client-latest docker-common \
    docker-latest docker-latest-logrotate \
    docker-logrotate docker-selinux \
    docker-engine-selinux docker-engine

# Add Docker's official repository. Set DOCKER_DISTRO to fedora on Fedora,
# rhel on RHEL, or centos on CentOS Stream, Rocky Linux and AlmaLinux.
DOCKER_DISTRO=fedora
if command -v dnf5 > /dev/null; then
    # dnf5, the default dnf from Fedora 41
    sudo dnf5 -y install dnf5-plugins
    sudo dnf5 config-manager addrepo --overwrite \
        --from-repofile="https://download.docker.com/linux/$DOCKER_DISTRO/docker-ce.repo"
else
    sudo dnf -y install dnf-plugins-core
    sudo dnf config-manager \
        --add-repo "https://download.docker.com/linux/$DOCKER_DISTRO/docker-ce.repo"
fi

# Install Docker and Git, and start Docker now and at every boot
sudo dnf install -y docker-ce docker-ce-cli \
    containerd.io docker-buildx-plugin \
    docker-compose-plugin git
sudo systemctl enable --now docker
```

## Ubuntu/Debian

```bash
# Download and install AWS CLI v2 for this machine's architecture
# (x86_64 or aarch64)
sudo apt-get update;
sudo apt-get install -y unzip ca-certificates curl gnupg;
sudo update-ca-certificates;
curl -fsSL "https://awscli.amazonaws.com/awscli-exe-linux-$(uname -m).zip" -o "awscliv2.zip" && \
    unzip -qo awscliv2.zip && \
    sudo ./aws/install --update && \
    rm -rf aws awscliv2.zip;

# Remove old Docker packages, if any are installed. Only installed ones are
# named, because apt-get stops at a package it has never heard of
for pkg in docker docker-engine docker.io docker-doc docker-compose \
    docker-compose-v2 podman-docker containerd runc; do
    if [[ "$(dpkg-query -W -f='${db:Status-Abbrev}' "$pkg" 2>/dev/null)" == ii* ]]; then
        sudo apt-get remove -y "$pkg";
    fi
done;

# Add Docker's official repository: linux/ubuntu (and the Ubuntu release)
# on Ubuntu and its derivatives, linux/debian on Debian
DOCKER_DISTRO=$(. /etc/os-release && if [ -n "${UBUNTU_CODENAME:-}" ]; then echo ubuntu; else echo debian; fi);
DOCKER_SUITE=$(. /etc/os-release && echo "${UBUNTU_CODENAME:-${DEBIAN_CODENAME:-$VERSION_CODENAME}}");
sudo mkdir -m 0755 -p /etc/apt/keyrings;
# --batch --yes: overwrite the key without asking, so pasting this again works
curl -fsSL "https://download.docker.com/linux/$DOCKER_DISTRO/gpg" | sudo gpg --batch --yes --dearmor -o /etc/apt/keyrings/docker.gpg;
echo \
  "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/$DOCKER_DISTRO $DOCKER_SUITE stable" \
  | sudo tee /etc/apt/sources.list.d/docker.list > /dev/null;
sudo chmod a+r /etc/apt/keyrings/docker.gpg;

# Install Docker and Git, and make sure Docker is running
sudo apt-get update;
sudo apt-get install -y \
    docker-ce docker-ce-cli containerd.io \
    docker-buildx-plugin docker-compose-plugin \
    git;
sudo systemctl enable --now docker;
```

## Shared steps (all distributions)

Between cloning and starting the stack, download the map data with the deploy script's download step. It needs the AWS CLI installed above and an AWS sign-in, and runs as your normal user. The data comes from a public AWS S3 bucket that takes no anonymous requests and bills the download to your AWS account, so set up the sign-in first: [Getting Access to the Map Data](../map-data-access.md) walks through it, and ends with `AWS_PROFILE=rbt` in `.env`. See also [Get the Map Data](../../README.md#get-the-map-data) in the main README.

```bash
# Clone the RBT project
git clone https://github.com/ReleasableBasemapTiles/rbt-local.git && \
    cd rbt-local

# The mapproxy container runs as uid/gid 1000 (Dockerfile.mapproxy) and
# writes to these directories, so they belong to 1000:1000 whatever your
# own uid is. (./deploy.sh runs these same steps.)
sudo chown -R 1000:1000 mapproxy/data mapproxy/locks mapproxy/tile_locks
# Directories 775, files 664. An older version of this step made the .txt
# files in mapproxy/locks and mapproxy/tile_locks executable, which git
# reports as a change -- a-x (remove execute) undoes that.
sudo chmod -R a-x,ug+rwX,o+rX mapproxy/data mapproxy/locks mapproxy/tile_locks
sudo chmod 775 nginx/cache

# Download the map data into tileserver/data/3857/ (add --4087 for the
# EPSG:4087 deployment), as your normal user -- not with sudo, which
# wouldn't find your AWS sign-in. Set that up first (see above).
./deploy.sh --download

# Start the RBT stack from the rbt-local directory. Docker needs root:
# prefix its commands with sudo, as here, or add yourself to the docker
# group (root-equivalent access) with `sudo usermod -aG docker $USER` and
# log out and back in. --wait makes it wait until every service passes its
# health check (TileserverGL can take a few minutes to open the map data), and
# fail if one doesn't.
sudo docker compose up -d --wait

# Check logs
sudo docker compose logs -f

# Stop the instance
sudo docker compose down --remove-orphans
```
