# Getting Access to the Map Data

RBT's map data is published in an Amazon S3 bucket (a storage folder in Amazon Web Services, AWS):

```text
s3://releasable-basemap-tiles/latest/
```

The bucket is public: there is no access list to get on. But it is a **Requester Pays** bucket, which means that whoever downloads from it pays AWS for the download, rather than the RBT team. AWS has to know whom to bill, so it turns away anonymous requests. In practice:

- **You need an AWS account** to download the map data.
- **Every download command must say that you accept the charge**, with `--request-payer requester`. The deploy scripts add that for you.

This page shows what is in the bucket, the two ways to get access, what a download costs, and what to do when one fails. Once you have access, `./deploy.sh` (or `.\deploy.ps1` on Windows) downloads the data for you -- see [Get the Map Data](../README.md#get-the-map-data) in the main README. The README's [Glossary](../README.md#glossary-of-terms) explains the AWS terms used here.

## What Is in the Bucket

The bucket is in the AWS region `us-east-1` (US East, N. Virginia). It has one folder per map projection. The deploy scripts use two of them, and download two files from each:

| File | Size on 20 December 2026 | Needed for |
| --- | --- | --- |
| `s3://releasable-basemap-tiles/latest/3857/RBT.mbtiles` | 118.1 GiB | Every deployment |
| `s3://releasable-basemap-tiles/latest/3857/TERRAIN.mbtiles` | 103.5 GiB | Every deployment |
| `s3://releasable-basemap-tiles/latest/4087/RBT.mbtiles` | 102.8 GiB | The [EPSG:4087 deployment](advanced/epsg-4087.md) only |
| `s3://releasable-basemap-tiles/latest/4087/TERRAIN.mbtiles` | 75.8 GiB | The [EPSG:4087 deployment](advanced/epsg-4087.md) only |

So the first download is about 222 GiB for the default deployment, and about 400 GiB for the EPSG:4087 deployment. (GiB is the unit the AWS CLI and the deploy scripts print; 1 GiB is about 1.07 GB.) After that you download only the new `RBT.mbtiles` that the RBT team publishes each month: `TERRAIN.mbtiles` doesn't change. A new `RBT.mbtiles` can be a different size, and the `aws s3 ls` command in [Option A](#option-a-download-with-your-own-aws-account) lists the current sizes.

Those two folders also hold `RBT.pmtiles` and `TERRAIN.pmtiles`, the same data in PMTiles format. The deploy scripts don't download those. They are there to copy into a bucket of your own if you [serve the map data from S3](advanced/pmtiles-s3.md) instead of from disk.

A third folder, `latest/3395/`, holds the map data in EPSG:3395 (World Mercator), as `RBT.btis` and `TERRAIN.btis`. This deployment doesn't use it, so the deploy scripts don't download it: MapProxy makes its EPSG:3395 layers by reprojecting the EPSG:3857 tiles. It is there if you need EPSG:3395 tiles for something else, and you can download it with `aws s3 cp`, as shown at the end of [Option A](#option-a-download-with-your-own-aws-account).

## Which Option Is Right for You?

| | Option A: your own AWS account | Option B: a role from the RBT team |
| --- | --- | --- |
| What it is | You sign in to AWS as yourself and download. Your AWS account pays AWS for the download | The RBT team creates a read-only role for your AWS account, and you download through that role |
| What you need | An AWS account | An AWS account, and an arrangement with the RBT program manager |
| Who sets it up | You | The RBT team, after you send them your AWS account ID |
| How long it takes | A few minutes | As long as the request takes |
| Choose it when | You want the data now. This suits most people | The RBT program manager has arranged this access with your organization |

## Before You Start

1. **An AWS account.** If your organization already has one, ask its administrator for a sign-in rather than opening another account. Otherwise follow [AWS's sign-up steps](https://docs.aws.amazon.com/accounts/latest/reference/getting-started.html). AWS asks for a payment method, because it bills the account for what it uses.

2. **A way to sign in from the command line.** That is either a pair of access keys (an access key ID and a secret access key) for your user, or a sign-in through your organization's IAM Identity Center. Your AWS administrator provides one or the other; [AWS's guide to command-line sign-in](https://docs.aws.amazon.com/cli/latest/userguide/cli-chap-authentication.html) describes both. Treat access keys like a password: never put them in email, chat, or a file you share.

3. **Permission to read the bucket.** In AWS, a sign-in can do only what its permissions allow, even on a public bucket. A sign-in with administrator access, or with AWS's `AmazonS3ReadOnlyAccess` policy, already has what it needs. Otherwise ask your AWS administrator to attach this policy to your user or role (Option A):

    ```json
    {
      "Version": "2012-10-17",
      "Statement": [
        {
          "Effect": "Allow",
          "Action": "s3:ListBucket",
          "Resource": "arn:aws:s3:::releasable-basemap-tiles"
        },
        {
          "Effect": "Allow",
          "Action": "s3:GetObject",
          "Resource": "arn:aws:s3:::releasable-basemap-tiles/*"
        }
      ]
    }
    ```

    For Option B you need a different permission instead, shown in [its steps](#option-b-use-a-role-from-the-rbt-team).

4. **The AWS CLI, version 2** -- the `aws` command. `./deploy.sh --init` (or `.\deploy.ps1 -Init`, in PowerShell opened as Administrator) installs it along with the other prerequisites, and the manual guides for [macOS](install/macos.md), [Linux](install/linux.md) and [Windows 11](install/windows.md) show how to install it by hand. To check:

    ```bash
    aws --version
    ```

    Expect a line that starts with `aws-cli/2`.

5. **Enough free disk space** for the files in the table above, plus the room the [README's requirements](../README.md#requirements) list.

## Option A: Download With Your Own AWS Account

Run these in a terminal, in the `rbt-local` folder.

1. **Store your sign-in in an AWS CLI profile named `rbt`.** With access keys:

    ```bash
    aws configure --profile rbt
    ```

    It asks four questions. Paste your access key ID and your secret access key, type `us-east-1` for the default region name, and press Enter at the output format.

    If your organization signs in through IAM Identity Center, run `aws configure sso --profile rbt` instead and answer its questions with the values your administrator gave you. That sign-in expires after some hours; `aws sso login --profile rbt` renews it.

2. **Check that the sign-in works:**

    ```bash
    aws sts get-caller-identity --profile rbt
    ```

    Expect a few lines naming your `UserId`, your 12-digit `Account` and your `Arn`. An error here is about your sign-in, not about the RBT bucket.

3. **List the bucket**, which checks your permissions and shows the current file sizes:

    ```bash
    aws s3 ls s3://releasable-basemap-tiles/latest/ --recursive --human-readable --request-payer requester --profile rbt
    ```

    Expect a line for each file in the bucket, each with a date, a size and a file name such as `latest/3857/RBT.mbtiles`.

4. **Tell the deploy scripts to use that profile.** Copy `.env.example` to `.env` if you haven't yet (`cp .env.example .env`, or `Copy-Item .env.example .env` in PowerShell), open `.env` in a text editor, and remove the `#` from this line:

    ```text
    AWS_PROFILE=rbt
    ```

    Skip this step if you stored your sign-in in the default profile (plain `aws configure`).

5. **Download the map data:**

    ```bash
    ./deploy.sh --download        # add --4087 for the EPSG:4087 deployment
    ```

    ```powershell
    powershell -ExecutionPolicy Bypass -File .\deploy.ps1 -Download   # add -Use4087 for the EPSG:4087 deployment
    ```

    Expect a line such as `Downloading RBT.mbtiles (118.1 GiB) from s3://releasable-basemap-tiles/latest/3857/RBT.mbtiles (the public bucket)`, followed by the AWS CLI's progress. It takes a while. A full `./deploy.sh` run includes this step, so you can run that instead.

To download a file by hand rather than with the script, add the same two options to `aws s3 cp`:

```bash
aws s3 cp s3://releasable-basemap-tiles/latest/3857/RBT.mbtiles tileserver/data/3857/RBT.mbtiles --request-payer requester --profile rbt
```

## Option B: Use a Role From the RBT Team

A role is a set of permissions that the RBT team creates in its own AWS account and lets your AWS account use. You still sign in as yourself; the AWS CLI then switches to the role for each request.

1. **Find your 12-digit AWS account ID.** With a working sign-in (steps 1 and 2 of [Option A](#option-a-download-with-your-own-aws-account), under any profile name):

    ```bash
    aws sts get-caller-identity --query Account --output text
    ```

    It is also in the menu at the top right of the AWS Console.

2. **Send the account ID to the RBT program manager** and ask for read access to the map data bucket. An account ID is not a secret, so email is fine. Never send access keys or passwords. The reply gives you the role's name, called its ARN, which looks like `arn:aws:iam::111122223333:role/example-role-name`, and possibly an "external ID".

3. **Make sure your own sign-in may use the role.** A sign-in with administrator access already can. Otherwise ask your AWS administrator to attach this policy to your user, with the ARN you were sent:

    ```json
    {
      "Version": "2012-10-17",
      "Statement": [
        {
          "Effect": "Allow",
          "Action": "sts:AssumeRole",
          "Resource": "arn:aws:iam::111122223333:role/example-role-name"
        }
      ]
    }
    ```

4. **Add an `rbt` profile that uses the role.** Open the AWS CLI's config file in a text editor -- `~/.aws/config` on macOS and Linux, `%USERPROFILE%\.aws\config` on Windows -- and add:

    ```ini
    [profile rbt]
    role_arn = arn:aws:iam::111122223333:role/example-role-name
    source_profile = default
    region = us-east-1
    ```

    Replace the `role_arn` value with the ARN you were sent. `source_profile` is the profile that holds your own sign-in: `default` if you ran plain `aws configure`, or the name you gave it. If you were sent an external ID, add a line `external_id = <that value>`. On an EC2 instance that signs in with its instance role, replace the `source_profile` line with `credential_source = Ec2InstanceMetadata`.

5. **Check that the role works:**

    ```bash
    aws sts get-caller-identity --profile rbt
    ```

    Expect an `Arn` that contains `assumed-role/`. Then list the bucket, as in step 3 of Option A.

6. **Set `AWS_PROFILE=rbt` in `.env` and download**, exactly as in steps 4 and 5 of Option A. The deploy scripts run the same commands for both options.

## What a Download Costs With Option A

AWS charges for data leaving S3, and the price depends on where the data goes. These are the rates for `us-east-1` on 20 December 2026, from the "Data transfer" tab of [Amazon S3 pricing](https://aws.amazon.com/s3/pricing/). Prices change, so check that page.

You pay for a file only when you download it, and you download each one only when it is new to you. `TERRAIN.mbtiles` doesn't change, so you download it once. The RBT team publishes a new `RBT.mbtiles` each month, and a new copy is the whole file again. So the first download costs the most, and each month after costs about half as much.

**The first download**, once: `RBT.mbtiles` and `TERRAIN.mbtiles` for each projection.

| You download to | AWS's rate | The default deployment (222 GiB) | The EPSG:4087 deployment (400 GiB) |
| --- | --- | --- | --- |
| A computer outside AWS, over the internet | $0.09 per GB | About $20 | About $36 |
| An AWS server in another region | $0.02 per GB ($0.01 to US East (Ohio)) | About $4.50 | About $8 |
| An AWS server (EC2 instance) or S3 bucket in `us-east-1` | No transfer charge | $0 | $0 |

**Each month after**: the new `RBT.mbtiles` for each projection, and nothing else.

| You download to | AWS's rate | The default deployment (118 GiB) | The EPSG:4087 deployment (221 GiB) |
| --- | --- | --- | --- |
| A computer outside AWS, over the internet | $0.09 per GB | About $11 | About $20 |
| An AWS server in another region | $0.02 per GB ($0.01 to US East (Ohio)) | About $2.40 | About $4.50 |
| An AWS server (EC2 instance) or S3 bucket in `us-east-1` | No transfer charge | $0 | $0 |

- **AWS's free allowance can lower the first row of each table.** Each AWS account's first 100 GB a month of transfer to the internet is free, counted across everything the account does. If nothing else has used it, that takes about $9 off a month's download, which brings the default deployment's monthly update down to about $2.
- **Requests cost a little too.** S3 charges a fraction of a cent per thousand requests. A full download comes to a few cents.
- **The deploy scripts download only what is new.** `./deploy.sh --download`, and a `./deploy.sh` run with no step, fetch `RBT.mbtiles` whenever the bucket's copy is newer than yours, and leave alone a `TERRAIN.mbtiles` you already have. Adding `--force` downloads both files again, at the first download's price. `./deploy.sh --deploy` never downloads, so use that for routine restarts, and `./deploy.sh --check` tells you when a newer copy exists without fetching it.
- **Storage is not your cost.** The RBT team pays to keep the files in the bucket.

## Troubleshooting

`./deploy.sh --check` (or `.\deploy.ps1 -Check`) is the quickest first step: it changes nothing, and its map-data lines say whether it could read the bucket.

- **`Unable to locate credentials`**: the AWS CLI found no sign-in. Do step 1 of Option A, and check that `.env` has `AWS_PROFILE=rbt` without a `#` in front. On Linux, run `./deploy.sh` as your normal user, not with `sudo`: the sign-in is stored in your own home folder, which `root` doesn't read.
- **`The config profile (rbt) could not be found`**: `AWS_PROFILE` names a profile that doesn't exist on this machine. `aws configure list-profiles` lists the ones that do.
- **`AccessDenied`, `Forbidden` or `403`**: AWS knows who you are but refused. Three causes, most likely first:
    - A command you typed yourself is missing `--request-payer requester`. The deploy scripts always send it.
    - Your sign-in's permissions don't allow reading the bucket. See step 3 of [Before You Start](#before-you-start).
    - With Option B, the role isn't ready yet, or the `role_arn` in your config file isn't the one you were sent.
- **`Anonymous users cannot invoke requests against Requester Pays buckets`**: the request was sent without a sign-in. Either a command has `--no-sign-request` in it, or your copy of this repository is from before the data moved to this bucket: run `git pull`.
- **`ExpiredToken`, `Token has expired`, or `Error loading SSO Token`**: a temporary sign-in ran out. Run `aws sso login --profile rbt`, or get fresh access keys, and start the download again.
- **`AccessDenied` that mentions `sts:AssumeRole`** (Option B): your sign-in may not use the role, or the role doesn't trust your account. Check the policy in step 3 of Option B, and that the account ID you sent is the one `aws sts get-caller-identity --query Account --output text` prints.
- **An SSL certificate error**: your network re-signs HTTPS traffic with its own certificate authority. Point `AWS_CA_BUNDLE` at that authority's PEM file, in `.env` or exported in your shell, and run the command again.
- **The download stopped part-way**: run the same command again. See [The Disk Fills Up, or a Download Was Interrupted](troubleshooting.md#the-disk-fills-up-or-a-download-was-interrupted).

Still stuck? Contact the RBT program manager, with the details in [Collecting diagnostics for support](operations.md#collecting-diagnostics-for-support) and the error message. Leave out your access keys.
