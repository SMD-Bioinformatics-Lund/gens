# Gens update

- [ ] Code has been manually reviewed.
- [ ] Code has been reviewed by a colleague or codex.
- [ ] CI checks pass.

## Prepare the testing PR

In the Gens repo, update the version in:

- [ ] `package.json`
- [ ] `__version__.py`

Do a PR and copy in this template.

## Repo setup

### Preparing the repo

- [ ] If needed - clone the repo into a new folder

```
$ git clone git@github.com:SMD-Bioinformatics-Lund/gens.git gens_test
$ cd gens_test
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
  - HG002 meta data
    - `hg002.upd-roh.bed.gz`
    - `hg002.meta.tsv`
    - `hg002.chr_meta.tsv`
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
$ npm run buildcp
```

### [Ready to Start](https://open.spotify.com/track/33X9miK4Xz7pNeVrc9RITG?si=585c6883db114395)

- [ ] Build and start the containers

```
$ docker compose -p gens_test up -d --build
```

### Setup the Scout database

- [ ] Import the Scout hg002 variant collection into mongo

```
$ docker compose -p gens_test exec mongodb /bin/bash
[mongodb] $ mongoimport --db scout --collection variant /dump/hg002_variants.json
```

# Testing the CLI

Access the CLI by:

```
docker compose -p gens_test exec gens /bin/bash
```

## Loading data

- [ ] Index the database

```
$ gens index
```

- [ ] Load chromosome info (retrieves information from the web).

```
$ gens load chromosomes --genome-build 38
$ gens load chromosomes --genome-build 37
```

- [ ] Try loading annotation tracks. This should load successfully. Warnings fine, crashes are not.

```
$ gens load annotations --file /dump/annotation_tracks --genome-build 38
```

- [ ] Load transcripts

First, download / copy into the `dump` folder:

```
# ~140 MB
wget https://ftp.ensembl.org/pub/release-116/gtf/homo_sapiens/Homo_sapiens.GRCh38.116.gtf.gz
wget https://ftp.ncbi.nlm.nih.gov/refseq/MANE/MANE_human/release_1.5/MANE.GRCh38.v1.5.summary.txt.gz
```

Then load them into Gens:

```
gens load transcripts -b 38 \
    --file /dump/Homo_sapiens.GRCh38.116.gtf.gz \
    --mane /dump/MANE.GRCh38.v1.5.summary.txt.gz
```

- [ ] For an hg19 installation, load the [GRCh37 release 87 reference files](admin_guide/load_gens_data.md#grch37-hg19) and verify that the default Genes track shows RUNX1 on chromosome 21.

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

- [ ] Load an additional trio case from YAML (in addition to the manual loading above)

This validates the case-loader workflow with a complete config file.

```
gens load case /dump/trio.yaml
```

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

- [ ] Type "RNU4-2" into the search box. It should be localized in chromosome 12. Is it represented as a single blue block? (I.e. a non protein coding transcript)

<img src="https://raw.githubusercontent.com/SMD-Bioinformatics-Lund/Documentation-resources/refs/heads/master/gens/update_checklist/rnu4_2.PNG" width=400 alt="RNU zoomed in">

### Context menus

Is content correctly displayed in the context menus for the different band tracks:

- [ ] Annotation track. Add mimisbrunnr. Click the first large band at chromosome 1. Does the content look sane. In particular check the comments and metadata parts.

<img src="https://raw.githubusercontent.com/SMD-Bioinformatics-Lund/Documentation-resources/refs/heads/master/gens/update_checklist/mimis_annots.PNG" width=400 alt="Mimis side menu">

- [ ] Variant bands. Does the content look sane?
- [ ] Gene bands. Does the content look sane?
- [ ] Sample annotation bands. Does the content look sane?

### Navigation

- [ ] Panning (arrow buttons, left/right arrow keys, space + drag)
- [ ] Zooming (zoom buttons, up/down arrow keys, shift + drag, shift + click, control + click)
- [ ] Direct navigation (writing a chromosome + region in the search box)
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
  - [ ] Navigate to the settings side menu. Unhide the track.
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
- [ ] Update the "Main sample" and press refresh updates the overview chart label and data

Export, reset and import of profile

- [ ] Export the current profile. It should download a JSON with the profile configurations.
- [ ] Reset the layout. It should change to the original (either no profile or a default profile).
- [ ] Upload the exported profile. It should reset back to the previous state.

## Multiple-chromosomes page

- [ ] Coverage for all chromosomes is shown correctly
- [ ] Sample annotation for chromosomes is shown correctly
- [ ] Updates to coverage Y max / min are reflected
- [ ] Updates to the main sample updates the label and the data
- [ ] Zooming is *not* reflected in the chromosome view
- [ ] Browser zooming changes y-axis of tracks but does not distort the x-distribution of the data

<img src="https://raw.githubusercontent.com/SMD-Bioinformatics-Lund/gens/refs/heads/dev/docs/img/chromosome_view.PNG" width=400 alt="Multiple chromosomes view">

## Cleanup

- [ ] Looking at performant actions (i.e. loading, jumping chromosome, zooming at different levels). Run a profiler for operations that feel slow. Resolve if needed.
- [ ] Check the web console. Any lingering console logs to remove?

# Test on Gens dev

Steps to prepare a container to run:

```
$ docker build -f Dockerfile -t clinicalgenomicslund/gens:<VERSION> .
$ docker push clinicalgenomicslund/gens
```

## CLI

- [ ] (If relevant) Try loading all the annotation tracks and make sure it completes without errors.

```
gens load annotations --file /access/annotation_tracks/ --genome-build 38
```

- [ ] Check for new ensembl version and update if available.

On host (check the versions)

```
curl --output ./Homo_sapiens.GRCh38.116.gtf.gz https://ftp.ensembl.org/pub/release-116/gtf/homo_sapiens/Homo_sapiens.GRCh38.116.gtf.gz
curl --output ./MANE.GRCh38.v1.5.summary.txt.gz https://ftp.ncbi.nlm.nih.gov/refseq/MANE/MANE_human/release_1.5/MANE.GRCh38.v1.5.summary.txt.gz
docker cp Homo_sapiens.GRCh38.116.gtf.gz <container ID>:/tmp
docker cp MANE.GRCh38.v1.5.summary.txt.gz <container ID>:/tmp
```

In container (this can take 5+ minutes).

Note: This can lead to high memory usage. Run it from a normal terminal and monitor the memory pressure using htop.
If issues persist here, consider batching inserts.

```
gens load transcripts -b 38 --file /tmp/Homo_sapiens.GRCh38.116.gtf.gz --mane /tmp/MANE.GRCh38.v1.5.summary.txt.gz --replace
```

## UI

General sanity check and testing things that cannot be tested in a test setup.

- [ ] The sample list looks correct
- [ ] Does the case link to Scout work? (On PGM1)
- [ ] Opening a trio for the the single-chromosome view, all tracks are shown (check the side menu under advanced settings to see all tracks). 
Expected tracks: Three cov tracks, three BAF tracks, variants for proband, sample annotations for proband, gene track
- [ ] Clicking variant links back to Scout
