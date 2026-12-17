# Gens update

- [ ] Before manual testing, ask the LLM to run through this checklist on a local Gens instance and flag obvious issues to me as soon as it finds them.
- [ ] Code has been manually reviewed.
- [ ] Code has been reviewed by a colleague or codex.
- [ ] CI passes on the release commit. Use `npm run ci:local` to run the same checks locally.

## Prepare the testing PR

In the Gens repo, update the version in:

- [ ] `package.json`
- [ ] `gens/__version__.py`

Do a PR and copy in this template.

## Repo setup

### Preparing the repo

- [ ] If needed - clone the repo into a new folder

```
git clone git@github.com:SMD-Bioinformatics-Lund/gens.git gens_test
cd gens_test
```

- [ ] Link in the /dump data folder

A "dump" folder with required files to setup a full trio, with references to Scout variants is available here: `/trannel/dev/resources/gens_test_data`.

Furthermore, current annotation tracks for testing can be copied from `/access/annotation_tracks`. Copy these into the folder `annotation_tracks` folder in the `dump` folder. Note - some of these contain sensitive data. Test loading all as a final step when running on Gens dev.

```
# Note: ~1.6 GB
rsync --bwlimit 20000 -avPh Trannel:/data/bnf/dev/jakob/data/gens_test_data dump
rsync --bwlimit 20000 -avPh Trannel:/access/annotation_tracks/{Mimisbrunnr.Lund-hg38.aed,DECIPHER.DDG2P.250216-hg38.aed,IlluminaRL100.dark.gene.annotations-hg38.aed} dump/annotation_tracks
```

This can be achieved by placing the `dump` folder in the repo and adding the following `docker-compose.override.yml`:

```
services:
  gens:
    volumes:
      - ./dump:/dump
  mongodb:
    volumes:
      - ./dump:/dump
```

The `dump` folder should contain:

- Scout db dump
  - `hg002_variants.json`
- Gens exports
  - Sample data
    - `hg00[234].baf.bed.gz`
    - `hg00[234].baf.bed.gz.tbi`
    - `hg00[234].cov.bed.gz`
    - `hg00[234].cov.bed.gz.tbi`
    - `hg00[234].overview.json.gz`
  - HG002 annotations and metadata
    - `hg002.upd.bed` and `hg002.roh.bed`
    - `hg002.meta.tsv`
    - `hg002.chr_meta.tsv`
  - `trio.yaml` for a separate [test case](admin_guide/load_gens_data.md#loading-a-full-case) with its own `case_id`
- Annotation tracks
  - `annotation_tracks`

If running the default configs, you might need to change the port of `gens_api_url` to `5000` in `config.toml`.

### Production settings for the front-end part

In `webpack.config.cjs`:

- [ ] Set `mode: 'production'`

In `tsconfig.json`:

- [ ] Turn off source map (used for debugging typescript): `sourceMap: false`
- [ ] Build and copy the web assets

```
npm run buildcp
```

### [Ready to Start](https://open.spotify.com/track/33X9miK4Xz7pNeVrc9RITG?si=585c6883db114395)

- [ ] Build and start the containers

```
docker compose -p gens_test up -d --build
```

### Setup the Scout database

- [ ] Import the Scout hg002 variant collection into mongo

```
docker compose -p gens_test exec mongodb mongoimport \
    --db scout --collection variant /dump/hg002_variants.json
```

# Testing the CLI

Access the CLI by:

```
docker compose -p gens_test exec gens /bin/bash
```

## Loading data

- [ ] Index the database

```
gens index
```

- [ ] Load chromosome info (retrieves information from the web).

```
gens load chromosomes --genome-build 38
gens load chromosomes --genome-build 37
```

- [ ] Try loading annotation tracks. This should load successfully. Warnings fine, crashes are not.

```
gens load annotations --file /dump/annotation_tracks --genome-build 38
```

### Load transcripts

- [ ] On the host, run the following commands from the repository root to download any missing reference files into `dump/`.

**GRCh38 (hg38)** uses the Ensembl GTF and MANE summary.

```bash
wget https://ftp.ensembl.org/pub/release-116/gtf/homo_sapiens/Homo_sapiens.GRCh38.116.gtf.gz
wget https://ftp.ncbi.nlm.nih.gov/refseq/MANE/MANE_human/release_1.5/MANE.GRCh38.v1.5.summary.txt.gz
```

The [GRCh37 (hg19) release 116 archive](admin_guide/load_gens_data.md#grch37-hg19) pairs the release 87 GTF with the release 116 gene and transcript tables. Keep them together in a release-specific directory.

```bash
wget https://ftp.ensembl.org/pub/grch37/release-116/gtf/homo_sapiens/Homo_sapiens.GRCh37.87.gtf.gz
wget https://ftp.ensembl.org/pub/grch37/release-116/mysql/homo_sapiens_core_116_37/gene.txt.gz
wget https://ftp.ensembl.org/pub/grch37/release-116/mysql/homo_sapiens_core_116_37/transcript.txt.gz
```

In the Gens container, run one import at a time. Check that each command reports a nonzero transcript count.

- [ ] Load hg38 transcripts.

```bash
gens load transcripts -b 38 \
    --file /dump/Homo_sapiens.GRCh38.116.gtf.gz \
    --mane /dump/MANE.GRCh38.v1.5.summary.txt.gz
```

- [ ] Load hg19 transcripts.

```bash
gens load transcripts -b 37 \
    --file /dump/grch37-116/Homo_sapiens.GRCh37.87.gtf.gz \
    --gene-table /dump/grch37-116/gene.txt.gz \
    --transcript-table /dump/grch37-116/transcript.txt.gz
```

### Load samples

- [ ] Load the HG002 sample

Using the exact name `hg002` here matters as it should match the variants for the Scout case previously loaded.

```
gens load sample \
    --sample-id hg002 \
    --case-id hg002 \
    --genome-build 38 \
    --baf /dump/hg002.baf.bed.gz \
    --coverage /dump/hg002.cov.bed.gz \
    --sample-type proband \
    --sex M \
    --meta /dump/hg002.meta.tsv \
    --meta /dump/hg002.chr_meta.tsv
```

- [ ] Repeat the load, then try the metadata update below. Both should exit with status `1` without prompting or changing the sample. Check `echo $?` after each command.

```bash
gens update sample --sample-id hg002 --case-id hg002 -b 38 --meta /dump/hg002.meta.tsv
```

- [ ] Load the sample annotation tracks.

```
gens load sample-annotation \
    --sample-id hg002 \
    --case-id hg002 \
    --genome-build 38 \
    --file /dump/hg002.upd.bed \
    --name "UPD"
gens load sample-annotation \
    --sample-id hg002 \
    --case-id hg002 \
    --genome-build 38 \
    --file /dump/hg002.roh.bed \
    --name "ROH"
```

- [ ] Load one synthetic interval for the [viewer checks](#search-and-track-refresh).

```bash
printf 'chromosome\tstart\tend\tname\tcolor\tcomments\nchr1\t1000100\t2000000\tDemo\t.\tFirst;;Second\n' > /tmp/gens-check.tsv
gens load sample-annotation --case-id hg002 --sample-id hg002 -b 38 \
    --name "TSV check" --tsv --file /tmp/gens-check.tsv
```

- [ ] Load the father (hg003)

```
gens load sample \
  --sample-id hg003 \
  --case-id hg002 \
  --genome-build 38 \
  --baf /dump/hg003.baf.bed.gz \
  --coverage /dump/hg003.cov.bed.gz \
  --sample-type relative \
  --sex M
```

- [ ] Load the mother (hg004)

```
gens load sample \
  --sample-id hg004 \
  --case-id hg002 \
  --genome-build 38 \
  --baf /dump/hg004.baf.bed.gz \
  --coverage /dump/hg004.cov.bed.gz \
  --sample-type relative \
  --sex F
```

- [ ] Run `gens load case /dump/trio.yaml` twice. The first run loads the trio. The second exits with status `1` before writing any samples.
- [ ] Run `gens load case --update /dump/trio.yaml`. Expect status `0`, all three samples listed as skipped and zero loaded.
- [ ] Confirm the [case tests](../tests/cli/test_sample.py) pass in CI. They cover duplicate sample IDs and track names, metadata and TSV track replacement with `--update --force`, and preservation of old data on an empty replacement track.

- [ ] Load the same sample ID for two different genome builds.

Use the same `sample_id` in two different cases, one for each build. This validates that build-specific routing and sample selection works when sample IDs overlap.

```
# Example hg38 record
gens load sample \
    --sample-id hg002 \
    --case-id hg002_hg38 \
    --genome-build 38 \
    --baf /dump/hg002.baf.bed.gz \
    --coverage /dump/hg002.cov.bed.gz \
    --sample-type proband \
    --sex M

# Example hg37 record
gens load sample \
    --sample-id hg002 \
    --case-id hg002_hg37 \
    --genome-build 37 \
    --baf /dump/hg002.baf.bed.gz \
    --coverage /dump/hg002.cov.bed.gz \
    --sample-type proband \
    --sex M
```

# Testing the GUI

Perform the tests with an open web console. Log messages are OK. Errors are usually not.

## Authentication

- [ ] Run with authentication disabled (`authentication = "disabled"`). Check that the app is reachable and data loads as expected. Check that you can access `/api` and `/api/docs`.
- [ ] Run with simple authentication (`GENS_AUTHENTICATION=simple`) and create a test user:

```
GENS_AUTHENTICATION=simple docker compose -p gens_test up -d --force-recreate
```

```
gens users create --email test.user@example.com --name "Test User"
```

- [ ] As logged out user, verify protected endpoints are blocked:
  - [ ] `/api/docs` redirects to login
  - [ ] `/api/openapi.json` returns unauthorized
  - [ ] `/api/samples/` returns unauthorized
- [ ] Log in as the created test user and verify the same endpoints are accessible.
- [ ] Log out and verify access is blocked again.

## Sample page

- [ ] Are expected samples present?
- [ ] If both hg37 and hg38 records were loaded for the same `sample_id`, verify both entries are shown and each case/sample link opens the correct build-specific view.
- [ ] Is the version number displayed to the top left updated?

<img src="https://raw.githubusercontent.com/SMD-Bioinformatics-Lund/gens/refs/heads/dev/docs/img/samples.PNG" width="400px">

## About page

- [ ] Information about the last db update is shown

## Track page

- [ ] Opening hg002. Do all tracks show up in the initial view?

Expected tracks:

- Chromosome ideogram
- Position track
- B allele frequency track
- Log2 ratio track
- Variant track
- Overview track
- Transcript track
- Annotation track (after selecting one)
- Sample annotation track

<img src="https://raw.githubusercontent.com/SMD-Bioinformatics-Lund/gens/refs/heads/dev/docs/img/single.PNG" width=400 alt="Single sample single chromosome view">

- [ ] Open the dev console (F12). It should be free from errors, warnings and unexpected console logs.

Opening a trio case. Are the additional tracks there:

- [ ] B allele frequency tracks for mother / father
- [ ] Log2 ratio tracks for mother / father
- [ ] Variant tracks for mother / father (seen in the tracks list in the settings menu)

Zooming in, and expanding tracks. Are details shown for the gene track?

- [ ] Transcript labels centered for the transcripts
- [ ] UTRs colored in gray

<img src="https://raw.githubusercontent.com/SMD-Bioinformatics-Lund/Documentation-resources/refs/heads/master/gens/update_checklist/genes_view.PNG" width=400 alt="Genes zoomed in">

### Search and track refresh

The [search tests](../frontend/js/components/input_controls.test.ts) cover searches during startup, failed requests and unsupported chromosomes.

- [ ] From the HG002 multi-chromosome view, press **S**, type `RNU4-2` and press **Enter**. Chromosome 12 opens with a single blue gene band. The match label fades after about two seconds. **Right** pans without a click.

<img src="https://raw.githubusercontent.com/SMD-Bioinformatics-Lund/Documentation-resources/refs/heads/master/gens/update_checklist/rnu4_2.PNG" width=400 alt="RNU zoomed in">

- [ ] Press **S** again. The entire field is selected. Search for `gens-no-match-470`. A no-match notice appears, the region stays put and the query remains editable. **Escape** restores the coordinates and keyboard navigation.
- [ ] Throttle the network in DevTools. Search for a gene on another chromosome. While the spinner is visible, replace the query with `1:1000000-1000500` and press **Enter**. The spinner clears and the late result never moves the view.
- [ ] Check that the ideogram marker is visible. Click the gray **TSV check** band. Expect **Demo** with exactly two comments, **First** and **Second**.
- [ ] Close the panel, press **Ctrl + Right** and return to `1:1000000-1000500` before chromosome 2 finishes loading. After all requests finish, check that the band and coverage still match the original view. Turn off throttling.

### Context menus

Is content correctly displayed in the context menus for the different band tracks:

- [ ] Annotation track. Add mimisbrunnr. Click the first large band at chromosome 1. Does the content look sane. In particular check the comments and metadata parts.

<img src="https://raw.githubusercontent.com/SMD-Bioinformatics-Lund/Documentation-resources/refs/heads/master/gens/update_checklist/mimis_annots.PNG" width=400 alt="Mimis side menu">

- [ ] Compare a variant's range and **Genotype call** with Scout. Use a known phased call if available. For the same subtype, `0|1` and `1|0` use the `0/1` color and `1|1` uses the `1/1` color.
- [ ] Open a sample for each build and click a band in the **Genes** track. Check the gene name and transcript ID against the loaded reference. Expect Ensembl canonical on hg19 and MANE or Ensembl canonical on hg38.

### Navigation

- [ ] Panning (arrow buttons, left/right arrow keys, space + drag)
- [ ] Zooming (zoom buttons, up/down arrow keys, shift + drag, shift + click, control + click)
- [ ] Clicking the overview chart
- [ ] Clicking bands in the chromosome ideogram (top track)
- [ ] Tracks can be expanded / collapse by right click
- [ ] Highlight mode works
  - [ ] Toggle using pen button or M
  - [ ] Add some highlights
  - [ ] Open setting menu and find the highlight. Click and see if you navigate to it.
  - [ ] Try removing a highlight by hovering and pressing the "X"
- [ ] Rearrange tracks by drag and drop
- [ ] Refresh the page. Make sure that the track arrangement + expanded state + hidden state is retained.

### Meta data

- [ ] Meta page opens without console errors
- [ ] Meta page contains key-value information on proband (%ROH)
- [ ] Meta page contains chromosome table
- [ ] Drag the edge to expand and show the full table.
- [ ] Warnings are preset for the chromosome column and indicated by a red badge in the top row.
- [ ] Test warning threshold ignore rules (`ignore_when`):
  - [ ] Open a male sample and verify that chromosome X rows matching the configured ignore rule do not show warning badges.
  - [ ] Temporarily remove/comment the `ignore_when` rule in `config.toml`, restart, and verify the warning appears.
  - [ ] Restore `ignore_when` and verify the warning is suppressed again.

<img src="https://raw.githubusercontent.com/SMD-Bioinformatics-Lund/Documentation-resources/refs/heads/master/gens/update_checklist/meta_side_page.PNG" width=400 alt="Meta">

### Settings

- [ ] Track settings
  - [ ] Open a dot track menu by clicking its label
  - [ ] Hide the track.
  - [ ] Change chromosomes, then show the track again. Its data should match the new chromosome.
- [ ] If more than 20 tracks are available, scroll past the first 20 in **Annotation sources** without typing. Select a later source and verify its track appears.
- [ ] Under **Toggle advanced settings → Screenshot display names**, apply and clear an alias. Labels update promptly and the **Samples** picker stays responsive.
- [ ] Adding / removing samples
  - [ ] In the settings menu, try removing a sample. The corresponding tracks should be removed.
  - [ ] In the settings menu, try adding a sample. The corresponding tracks should be added at the bottom of the tracks.
- [ ] Try changing the variant threshold to 0. More bands should appear in chromosome 1 (both dels and dups).
- [ ] Try updating the default Y-axis range (`Default cov y-range` under `Toggle advanced settings`) and click apply. All coverage tracks should change Y-axis.
- [ ] Persistent settings
  - [ ] Try adjusting track height
  - [ ] Assign at least two annotation tracks as "Color tracks by" (multi-select)
  - [ ] Verify highlighted regions are combined from both selected sources
  - [ ] Switch to a different chromosome and ensure highlighting comes from the selected sources for that chromosome
  - [ ] Add another annotation track and place it at the top
  - [ ] Expand / collapse annotation tracks and the gene track
  - [ ] Change the variant threshold
  - [ ] Refresh the page. These settings should persist.
- [ ] In the trio, switch **Main sample** from HG002 to a parent and click **Apply main sample selection**. Check that the overview labels, BAF and coverage all follow the parent.

Export, reset and import of profile

- [ ] Export the current profile. It should download a JSON with the profile configurations.
- [ ] Reset the layout. It should change to the original (either no profile or a default profile).
- [ ] Upload the exported profile. It should reset back to the previous state.

## Multiple-chromosomes page

- [ ] Coverage for all chromosomes is shown correctly
- [ ] Sample annotation for chromosomes is shown correctly
- [ ] Updates to coverage Y max / min are reflected
- [ ] Switch **Main sample** back to HG002. Its label, coverage and gray band on chromosome 1 should return together. Switch to a parent and back quickly. All three should still match HG002.
- [ ] Zooming is *not* reflected in the chromosome view
- [ ] Browser zooming changes y-axis of tracks but does not distort the x-distribution of the data

<img src="https://raw.githubusercontent.com/SMD-Bioinformatics-Lund/gens/refs/heads/dev/docs/img/chromosome_view.PNG" width=400 alt="Multiple chromosomes view">

## Cleanup

- [ ] Looking at performant actions (i.e. loading, jumping chromosome, zooming at different levels). Run a profiler for operations that feel slow. Resolve if needed.
- [ ] Check the web console. Any lingering console logs to remove?

# Test on Gens dev

Replace `<VERSION>` with the same release version in both commands.

```
docker build -f Dockerfile -t "clinicalgenomicslund/gens:<VERSION>" .
```

Push the image after the build succeeds.

```
docker push "clinicalgenomicslund/gens:<VERSION>"
```

## CLI

- [ ] (If relevant) Try loading all the annotation tracks and make sure it completes without errors.

```
gens load annotations --file /access/annotation_tracks/ --genome-build 38
```

- [ ] Check for newer Ensembl releases for each build in use. Download the matching [transcript files](#load-transcripts) on the host, adjusting the versions if needed.

From the repository root, copy the files for the build you want to refresh. Replace `CONTAINER_ID` with the Gens container name or ID.

```bash
# hg38
docker cp dump/Homo_sapiens.GRCh38.116.gtf.gz CONTAINER_ID:/tmp/
docker cp dump/MANE.GRCh38.v1.5.summary.txt.gz CONTAINER_ID:/tmp/
```

```bash
# hg19
docker cp dump/grch37-116/Homo_sapiens.GRCh37.87.gtf.gz CONTAINER_ID:/tmp/
docker cp dump/grch37-116/gene.txt.gz CONTAINER_ID:/tmp/
docker cp dump/grch37-116/transcript.txt.gz CONTAINER_ID:/tmp/
```

In the container, refresh one build at a time. Each import can take several minutes. Monitor memory usage with `htop`. The `--replace` flag skips confirmation.

```bash
gens load transcripts -b 38 \
    --file /tmp/Homo_sapiens.GRCh38.116.gtf.gz \
    --mane /tmp/MANE.GRCh38.v1.5.summary.txt.gz \
    --replace
```

```bash
gens load transcripts -b 37 \
    --file /tmp/Homo_sapiens.GRCh37.87.gtf.gz \
    --gene-table /tmp/gene.txt.gz \
    --transcript-table /tmp/transcript.txt.gz \
    --replace
```

## UI

General sanity check and testing things that cannot be tested in a test setup.

- [ ] The sample list looks correct
- [ ] Does the case link to Scout work? (On PGM1)
- [ ] Opening a trio for the the single-chromosome view, all tracks are shown (check the side menu under advanced settings to see all tracks). 
Expected tracks: Three cov tracks, three BAF tracks, variants for proband, sample annotations for proband, gene track
- [ ] Clicking variant links back to Scout
