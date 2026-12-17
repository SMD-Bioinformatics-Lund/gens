# Single-chromosome view

* [Tracks](#tracks)
* [Opening multiple samples](#opening-multiple-samples)
* [Expand / collapse tracks](#expand--collapse-tracks)
* [Open the context menu](#open-the-context-menu)
* [Annotation tracks](#annotation-tracks)
* [Highlights](#highlights)

## Tracks

The default tracks are:

* B allele frequency (BAF).
* Log2 coverage ratio (cov). Dots outside the Y-range are rendered in red at the min/max y-value.
* Genes track showing reference transcripts for the active genome build.
* Chromosome ideogram (top). You can navigate the chromosome by clicking on any band.
* The overview track (bottom) displaying BAF and cov for all chromosomes. You can navigate to any chromosome by clicking in this track.

The Genes and gene list tracks display Ensembl canonical transcripts on GRCh37.
On GRCh38, they display MANE Select, MANE Plus Clinical, and Ensembl canonical
transcripts. If the Genes track is empty, check that the transcript reference
for the active build has been loaded. The track uses these build-specific
categories automatically. See [loading gene information](../admin_guide/load_gens_data.md#gene-information).

Optionally, more tracks can be shown:

* Structural variants. These are retrieved from external software (currently hard-coded to use Scout).
* Global annotation tracks, loaded from bed, tsv or aed. One or more can be selected in the settings menu.
* Sample specific tracks. Below, a track showing UPD and ROH ranges is shown.

<img src="../img/single.PNG" width="800">

## Navigation

You can zoom using the buttons or the up/down arrow keys.

<img src="../img/controls_zoom.PNG" width="400">

You can also zoom into any area by pressing shift and dragging with the mouse.

You can pan using the buttons or the left/right arrow keys. You can also press space and drag the mouse to pan.

<img src="../img/controls_arrows.PNG" width="400">

You can at any point reset the zoom to the current chromosome by clicking the reset button (top bar, between right pan and the search field) or "R" key.

<img src="https://raw.githubusercontent.com/SMD-Bioinformatics-Lund/Documentation-resources/refs/heads/master/gens/navigation.gif" width="800">

You can navigate between chromosomes by clicking the overview plot at the bottom of the screen, or pressing control + arrows.

Press **S** in either view to select the search field. Type a chromosome, a range such as `1:100-200`, a gene or an annotation and press **Enter**. A match opens the region in the single-chromosome view, where you can use the arrow keys immediately. If the search fails or finds no match, you can edit the query and try again. Press **Escape** to cancel and return to the viewer.

<img src="../img/controls_search_field.PNG" width="400">

## Opening multiple samples

When opening a full case, the view is similar, but will display BAF and coverage tracks for all included samples. Variant tracks for non-proband (i.e. mother / father) are available but hidden by default. Then can be shown in the settings menu.

<img src="../img/trio.PNG" width="800">

Additional samples can be included through the settings menu.

## Expand / collapse tracks

Tracks can be expanded by right-clicking on them. For dot-tracks this simply expands the screen size. For band tracks, it expands such that there are no overlaps among the bands.

<img src="../img/before_expansion.PNG" width="800">

<img src="../img/after_expansion.PNG" width="800">

Tracks can be expanded by right clicking. For dot-tracks, this simply increases the height of the track. For band tracks,
it expands to show all overlapping bands.

<img src="https://raw.githubusercontent.com/SMD-Bioinformatics-Lund/Documentation-resources/refs/heads/master/gens/expanding.gif" width="800">

The collapsed / expanded heights of tracks can be configured in the settings menu.

## Open the context menu

Clicking any bands in the band tracks opens additional information. Here, a band in the annotation track is clicked.

<img src="../img/annotations.PNG" width="800">

## Annotation tracks

You can select annotation tracks to display in the settings menu.

<img src="https://raw.githubusercontent.com/SMD-Bioinformatics-Lund/Documentation-resources/refs/heads/master/gens/multiple_annotation_tracks.gif" width="800">

You can select one annotation track to color the backgrounds of other tracks.

<img src="https://raw.githubusercontent.com/SMD-Bioinformatics-Lund/Documentation-resources/refs/heads/master/gens/mimisbrunnr.gif" width="800">

## Rearrange tracks

Tracks can be rearranged by dragging the Y-axis (gray box at the left). 

<img src="https://raw.githubusercontent.com/SMD-Bioinformatics-Lund/Documentation-resources/refs/heads/master/gens/dragging.gif" width="800">

They can also be rearranged in the settings menu.

## Adjust track heights

Track heights (both collapsed and expanded) can be adjusted in the settings menu.

<img src="https://raw.githubusercontent.com/SMD-Bioinformatics-Lund/Documentation-resources/refs/heads/master/gens/changing_height.gif" width="800">

#### Highlights

Highlights lets you mark a region, see it across all tracks and later quickly navigate back to it.

These highlights can be placed in several way.

1. Enter highlight mode (shortcut M or the pencil button)
2. Click and drag

<img src="https://raw.githubusercontent.com/SMD-Bioinformatics-Lund/Documentation-resources/refs/heads/master/gens/add_highlights.gif" width="800">

Highlights can be removed by hovering over and pressing the "X", or by the settings menu.

<img src="https://raw.githubusercontent.com/SMD-Bioinformatics-Lund/Documentation-resources/refs/heads/master/gens/remove_highlights.gif" width="800">

You can quickly navigate to any highlight through the settings menu.

<img src="https://raw.githubusercontent.com/SMD-Bioinformatics-Lund/Documentation-resources/refs/heads/master/gens/navigate_highlights.gif" width="800">

You can hide tracks though the track menu or the settings page.

You can unhide tracks through the settings page.

<img src="https://raw.githubusercontent.com/SMD-Bioinformatics-Lund/Documentation-resources/refs/heads/master/gens/hide_unhide.gif" width="800">


