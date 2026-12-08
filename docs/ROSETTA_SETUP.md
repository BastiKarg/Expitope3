# Rosetta setup for the Linux worker

Rosetta is installed separately; this repository does not include its source,
binaries or database. Obtain a release under the applicable terms through the
[official download page](https://rosettacommons.org/software/download/).
Follow the [official build guide](https://docs.rosettacommons.org/docs/latest/build_documentation/Build-Documentation)
for your selected release. Record its version and compiler in your environment.

On Ubuntu/WSL, install build tools in your Linux environment:

```bash
sudo apt-get update
sudo apt-get install build-essential python3 zlib1g-dev
bash scripts/setup_rosetta.sh /path/to/rosetta/main/source 2
```

The helper builds `relax`, `docking_prepack_protocol` and `docking_protocol`
from an already downloaded source tree. It does not accept licenses, download
Rosetta, modify the operating system or install AlphaFold. Adjust the build job
count to available RAM/CPU. Run each resulting executable with `-help` and set
`-database /path/to/rosetta/main/database` for a smoke test.

The copied scripts reference both the 2021.16.61629 bundle and release-371,
including MPI builds and a 126-process/10,000-structure workload. These are
historical assumptions, not recommended defaults for a workstation. Start with
one structure in an isolated directory; compare to a known original result.
Do not launch the legacy queue consumer against user jobs.

Mutation and alanine scans need additional restoration: identify the exact
mutation executable or protocol, chain naming, residue numbering, relaxation
flags and docking partners used for each workflow. Merely installing the three
core binaries does not make those workflows operational. MPI requires a
separate MPI toolchain/build as described in the official guide.

Status: setup helper prepared, but no Linux/WSL Rosetta build or scientific
end-to-end run has been executed on this Windows machine.

## Local source installation prepared

The supplied `kanu/rosetta_source_3.15_bundle.tar.bz2` was verified against
the official MD5 (`e66ed0dacfe3ba680bc36caf7fb13568`) and fully extracted to
`/opt/expitope3-rosetta-3.15/rosetta.source.release-408` in Ubuntu-22.04.
Build tools (GCC 11, make, zlib development files) are installed.
SCons dry-run for the three core applications succeeds. Compilation and
executable tests have NOT been performed yet.

Enter WSL from a Windows terminal (including a MobaXterm local terminal):

```text
wsl.exe -d Ubuntu-22.04 -u root
```

Then run inside WSL:

```bash
set -o pipefail
cd /opt/expitope3-rosetta-3.15/rosetta.source.release-408/main/source
python3 scons.py -j4 mode=release relax docking_prepack_protocol docking_protocol \
  2>&1 | tee /opt/expitope3-rosetta-3.15/build.log
```

Keep the terminal open until this finishes. Rerunning the same command can
reuse completed build products. Do not start a second build concurrently in
the same source tree. A successful build is not yet a validated Expitope
Rosetta workflow; binary startup and a small structure test must follow.

The copied `kanu/3d/rosetta_bin_linux_2021.16.61629_bundle/main/` currently
contains documentation/tests/tools but lacks `source/bin/` and `database/`.
Its directory name alone does not indicate a complete executable installation.
