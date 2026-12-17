# Loading data into Gens

After installation, you can load data into the Gens database using the included CLI.

```bash
gens load --help
```

## Chromosome sizes

Gens requires chromosome sizes together with band and centromere information. By default, this command downloads assembly data from Ensembl/EBI.

```bash
gens load chromosomes --genome-build 38
```

This will fetch the karyotype for the selected build and replace any previous entries.

To use a local assembly JSON file, pass `--file`. Check that the file matches `--genome-build` before loading. Gens uses the build you specify and may still query EBI for missing centromere positions.

## Gene information

`gens load transcripts` loads transcripts from chromosomes `1`–`22`, `X`, `Y` and `MT`. Each transcript must have a `gene_name` attribute in the GTF. 

Select the assembly with `-b` or `--genome-build`. The Genes and gene list tracks show Ensembl canonical transcripts on GRCh37 and MANE Select, MANE Plus Clinical and Ensembl canonical transcripts on GRCh38.

### GRCh37 (hg19)

Use the GTF and core tables from the Ensembl release 116 GRCh37 archive. The archive pairs the release 87 GTF with the release 116 core tables. The GTF lacks canonical transcript tags, so Gens matches the selections from the tables by Ensembl gene ID, transcript ID and transcript version.

```bash
curl -fLO https://ftp.ensembl.org/pub/grch37/release-116/gtf/homo_sapiens/Homo_sapiens.GRCh37.87.gtf.gz
curl -fLO https://ftp.ensembl.org/pub/grch37/release-116/mysql/homo_sapiens_core_116_37/gene.txt.gz
curl -fLO https://ftp.ensembl.org/pub/grch37/release-116/mysql/homo_sapiens_core_116_37/transcript.txt.gz
gens load transcripts -b 37 --file Homo_sapiens.GRCh37.87.gtf.gz \
    --gene-table gene.txt.gz --transcript-table transcript.txt.gz
```

### GRCh38 (hg38)

Use the Ensembl release 116 GTF and the MANE 1.5 summary. The MANE summary supplies the MANE status, HGNC ID and RefSeq ID for matching transcripts. Gens recognizes the GTF's `Ensembl_canonical` tag on other transcripts. The `--gene-table` and `--transcript-table` options are exclusive to GRCh37.

```bash
curl -fLO https://ftp.ensembl.org/pub/release-116/gtf/homo_sapiens/Homo_sapiens.GRCh38.116.gtf.gz
curl -fLO https://ftp.ncbi.nlm.nih.gov/refseq/MANE/MANE_human/release_1.5/MANE.GRCh38.v1.5.summary.txt.gz
gens load transcripts -b 38 --file Homo_sapiens.GRCh38.116.gtf.gz \
    --mane MANE.GRCh38.v1.5.summary.txt.gz
```

### Updating an existing build

To refresh a build, supply its complete reference files. If the build already has transcripts, Gens asks for confirmation before reading the files. Answer `y` to replace that build or press Enter to cancel. Use `--replace` to skip the prompt. First imports need no confirmation.

Gens stages the new transcripts and the other build's existing records in `transcripts_loading`. MongoDB [publishes the complete collection atomically](https://www.mongodb.com/docs/manual/reference/operator/aggregation/out/#replace-existing-collection). A failed batch or failed publication leaves the live reference intact. Allow temporary disk space for the staged collection and MongoDB's indexed replacement copy.

Gens refreshes the cache timestamp after publication. If that update fails, the new transcripts are already live. Gens runs one import at a time. If a terminated loader leaves `transcripts_loading` behind, confirm that all transcript imports have stopped before dropping that temporary collection.

## Loading samples into Gens

Each sample requires a coverage file and a BAF file. Both files must be gzip-compressed data files with matching tabix index files (`.tbi`). Provide a sample ID (`--sample-id`), case ID (`--case-id`), and genome build (`--genome-build` or `-b`) when loading.

Sample types such as `proband`, `relative` and `tumor` help determine the [main sample](../user_guide/multi_chromosomes_view.md) and [layout profile](../user_guide/settings.md#save-and-restore-a-layout). Sex is optional.

Input files can be generated from standardized coverage output and a gVCF as described in [Generate sample data](./generate_gens_data.md). The script creates tabix-indexed files named `<SAMPLE_ID>.cov.bed.gz` and `<SAMPLE_ID>.baf.bed.gz`.

Gens checks the first row of each compressed file for at least four tab-separated columns. The first must use `zoom_chrom` (for example `a_1`, `d_22` or `0_X`), followed by numeric start, end and value columns.

### Loading a single sample

Samples can be loaded one at a time:

```bash
gens load sample \
    --sample-id hg002 \
    --case-id giab-trio \
    --genome-build 38 \
    --baf /path/to/baf.bed.gz \
    --coverage /path/to/coverage.bed.gz \
    --sample-type proband \
    --sex M
```

Loaded samples are organized by case and genome build. For example, you can compose a trio case by loading three samples under the same case ID and build.

If you want a display label that differs from the internal case ID, add `--display-case-id`.

If the sample already exists for that case and genome build, `gens load sample` exits with status `1` unless you add `--force`.

A forced overwrite replaces all metadata with the files you pass using `--meta` and clears all sample annotation tracks. If you omit `--meta`, the overwritten sample has no metadata.

### Updating an existing sample

Use `gens update sample` to update sample fields after loading (for example sample type, sex, BAF/coverage paths, or metadata).

```bash
gens update sample \
    --sample-id hg002 \
    --case-id giab-trio \
    --genome-build 38 \
    --sample-type proband \
    --sex M \
    --meta /path/to/hg002.meta.tsv \
    --force
```

Notes:

* `--sample-id`, `--case-id`, and `--genome-build` identify the sample to update.
* `--meta` adds a new metadata file. Use `--force` to replace an entry with the same filename. Other metadata entries stay attached to the sample.
* If the filename already exists and you omit `--force`, Gens exits with status `1` before saving any changes.
* Repeat the command with a different `--meta` file to update multiple metadata files.

### Loading a full case

Alternatively, you can load a full case from a Gens YAML file.

Gens rejects repeated sample IDs and repeated annotation track names within a sample before loading any samples.

| Command | What it does |
| --- | --- |
| `gens load case example_case.yaml` | Creates a new case. If the internal `case_id` already exists, the command exits with status `1` before loading any samples. |
| `gens load case --update example_case.yaml` | Creates a case or adds samples to an existing one. It skips existing samples before opening their files and lists the skips. The command exits with status `0` on success, even if it skips every sample. |
| `gens load case --update --force example_case.yaml` | Adds new samples and overwrites matching samples listed in the YAML. |

A forced overwrite uses the fields from the YAML and clears omitted optional fields such as `sex` and `sample_type`. The `meta_files` and `sample_annotations` lists supply all the metadata and annotation tracks for the overwritten sample. Omit a list or set it to `[]` to clear that type of data.

Gens checks each sample's annotation files before saving that sample. If a file is missing or invalid, earlier writes stay saved. Fix the file and retry with `--update`, adding `--force` when you intend to overwrite samples.

Save the case as `example_case.yaml`. Include `case_id`, `genome_build` and at least one entry under `samples`. Each sample requires `sample_id`, `baf` and `coverage`.

```yaml
case_id: 'example_case_id'
display_case_id: 'GIAB Trio'
genome_build: 38
samples:
  - sample_id: 'hg002'
    baf: '/access/wgs/plot_data/hg002.baf.bed.gz'
    coverage: '/access/wgs/plot_data/hg002.cov.bed.gz'
    sample_type: 'proband'
    sex: 'M'
    meta_files:
      - '/access/wgs/plot_data/hg002.meta.tsv'
      - '/access/wgs/plot_data/hg002.chrom_meta.tsv'
    sample_annotations:
      - file: '/access/wgs/plot_data/hg002.gens_track.roh.bed'
        name: 'LOH'
      - file: '/access/wgs/plot_data/hg002.gens_track.upd.bed'
        name: 'UPD'
  - sample_id: 'hg004'
    baf: '/access/wgs/plot_data/hg004.baf.bed.gz'
    coverage: '/access/wgs/plot_data/hg004.cov.bed.gz'
    sample_type: 'mother'
    sex: 'F'
  - sample_id: 'hg003'
    baf: '/access/wgs/plot_data/hg003.baf.bed.gz'
    coverage: '/access/wgs/plot_data/hg003.cov.bed.gz'
    sample_type: 'father'
    sex: 'M'
```

```bash
gens load case example_case.yaml
```

For this example, the summary should report three samples, two metadata files and two annotation tracks.

### Sample metadata

Use `--meta` to load a TSV file with one entry per row. Include `type` and `value` columns and, optionally, `color`. Gens uses the first other column as the row label in the [sample information panel](../user_guide/meta_data.md).

You can provide `--meta` multiple times in `gens load sample` to load several metadata files in a single command.

Example with row names:

```tsv
sample	type	value	color
first	A	valA	rgb(1,2,3)
second	B	valB	.
.	C	valC	rgb(4,5,6)
```

Example without row names (displayed as key-value pairs):

```tsv
type	value
gender	female
library	PCR-free
```

For example, to add metadata stored in two files, run:

```bash
gens load sample \
    --sample-id SAMPLE1 \
    --case-id CASE1 \
    --genome-build 38 \
    --baf SAMPLE1.baf.bed.gz \
    --coverage SAMPLE1.cov.bed.gz \
    --meta SAMPLE1_meta.tsv \
    --meta SAMPLE1_chr_meta.tsv
```

### Loading extra sample tracks

Load the sample before adding its annotation tracks. Gens reads the annotation files as BED by default.

```bash
gens load sample-annotation \
    --sample-id SAMPLE1 \
    --case-id CASE1 \
    --genome-build 38 \
    --file extra_track.bed \
    --name "CNV calls"
```

If a track with the same name already exists for that sample/case/build, add `--force` to overwrite without confirmation.

#### Sample annotation TSV files

To load a [TSV annotation file](#tsv-format) directly, add `--tsv` to the command above and pass the TSV file with `--file`. In a case YAML file, set `format: tsv` on the `sample_annotations` entry.

```yaml
case_id: demo-case
genome_build: 38
samples:
  - sample_id: demo-sample
    baf: data/demo.baf.bed.gz
    coverage: data/demo.cov.bed.gz
    sample_annotations:
      - name: CNV calls
        file: tracks/cnv_calls.tsv
        format: tsv
```

Relative paths are resolved from the case YAML file. BED is the default when
`format` is omitted. Each TSV needs at least one interval, and its optional
`comments` column appears in the interval details panel.

## Loading annotation tracks

Annotation tracks are stored in the database and can be loaded from BED, AED, or TSV files.

```bash
gens load annotations -b 38 -f /path/to/annotation_files
```

Pass a single file or directory to `--file`. Gens reads files ending in `.bed`, `.aed` or `.tsv` and uses the filename without its extension as the track name. Loading the same track name again for that build replaces its annotations.

Use `--tsv` to parse a supported file as TSV or `--ignore-errors` to skip invalid AED entries.

### File formats

BED and TSV intervals use a zero-based start and an exclusive end. The viewer displays one-based coordinates, so an input interval of `0` to `100` appears as `1-100`.

#### TSV format

Include a header with `chromosome`, `start` and `stop` (or `end`). Column names are case-insensitive. The optional columns are `name`, `color` and `comments`. Separate multiple comments with a semicolon. Blank colors and `.` appear gray.

```tsv
chromosome	start	stop	name	color	comments
1	809860	1565798	Region A	rgb(1,2,3)	A comment
1	852889	1616947	Region B	.	Another comment
X	10000	25000	Region C	rgb(4,5,6)	First; second
```

To try the included pseudoautosomal region (PAR) tracks, run the command for your build from the repository root.

```bash
# GRCh38 / hg38
gens load annotations -b 38 -f docs/admin_guide/example_tracks/par_regions_hg38_pink.tsv

# GRCh37 / hg19
gens load annotations -b 37 -f docs/admin_guide/example_tracks/par_regions_hg19_pink.tsv
```

#### BED format

Use at least nine tab-separated columns, with the same number on each row. Gens reads the name from column 4 and the color from column 9. Use `rgb(0,0,255)` for blue or `.` for the default gray. Lines starting with `#` are ignored.

```
# chrom	start	end	name	score	strand	thickStart	thickEnd	itemRgb
1	809860	1565798	Region A	.	.	.	.	rgb(0,0,255)
1	852889	1616947	Region B	.	.	.	.	.
```

#### AED format

AED is a custom format written by [ChAS](https://assets.thermofisher.com/TFS-Assets/LSG/manuals/ChAS_Manual.pdf).

### Loading annotations from UCSC

Download the DGV bigBed (`.bb`) track from [UCSC](https://genome.ucsc.edu/cgi-bin/hgTables?db=hg19&hgta_group=varRep&hgta_track=dgvPlus&hgta_table=dgvMerged&hgta_doSchema=describe+table+schema).

Convert the hg19 file with [bigBedToBed](https://hgdownload.soe.ucsc.edu/admin/exe/linux.x86_64.v479/bigBedToBed), then load the resulting TSV.

```bash
./bigBedToBed dgvMerged.bb dgvMerged.bed
printf 'chromosome\tstart\tstop\tname\tcolor\n' > dgvMerged.tsv
cut -f1-4,9 dgvMerged.bed >> dgvMerged.tsv
gens load annotations -b 37 -f dgvMerged.tsv
```
