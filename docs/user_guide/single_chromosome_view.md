# Single-chromosome view

* [Tracks](#tracks)
* [Navigation](#navigation)
* [Opening multiple samples](#opening-multiple-samples)
* [Expand / collapse tracks](#expand--collapse-tracks)
* [Open the context menu](#open-the-context-menu)
* [Annotation tracks](#annotation-tracks)
* [Rearrange tracks](#rearrange-tracks)
* [Adjust track heights](#adjust-track-heights)
* [Highlights](#highlights)
* [Hide and show tracks](#hide-and-show-tracks)

## Tracks

A GRCh38 case can show these tracks.

* B allele frequency (BAF).
* Log2 coverage ratio (cov). Dots outside the Y-range are rendered in red at the min/max y-value.
* Genes track showing Ensembl canonical transcripts and, on hg38, MANE transcripts. Zoom in and expand the track to see MANE Select and MANE Plus Clinical on separate, labeled rows when both are available.
* Chromosome ideogram (top). You can navigate the chromosome by clicking on any band.
* The overview plots at the bottom show BAF and coverage across all chromosomes for the [main sample](multi_chromosomes_view.md). Click a chromosome to open it.

Click a gene band to see its **Transcript ID**. The **MANE** field shows `Ensembl canonical` on GRCh37. With the [GRCh38 reference](../admin_guide/load_gens_data.md#grch38-hg38), it can also show `MANE Select` or `MANE Plus Clinical`.

You can also display structural variants from Scout, global annotations and sample-specific tracks such as the UPD and ROH ranges below.

<img src="../img/single.PNG" width="800">

## Navigation

Use the zoom buttons or **Up** and **Down** to zoom. Hold **Shift** and drag to zoom in on a region.

<img src="../img/controls_zoom.PNG" width="400">

Use the pan buttons or **Left** and **Right** to pan. You can also hold **Space** and drag.

<img src="../img/controls_arrows.PNG" width="400">

Press **R** or click **Reset zoom** beside the search field to see the whole chromosome.

<img src="https://raw.githubusercontent.com/SMD-Bioinformatics-Lund/Documentation-resources/refs/heads/master/gens/navigation.gif" width="800">

Press **Ctrl + Left** or **Ctrl + Right** to change chromosomes.

Press **S** in either view to select the search field. Type a chromosome, a range such as `1:100-200`, a gene or an annotation and press **Enter**. A match opens the region in the single-chromosome view, where you can use the arrow keys immediately. If the search fails or finds no match, you can edit the query and try again. Press **Escape** to cancel and return to the viewer.

<img src="../img/controls_search_field.PNG" width="400">

## Opening multiple samples

Open a case to compare BAF and coverage across its samples. The active [layout profile](settings.md#save-and-restore-a-layout) determines which tracks are visible.

<img src="../img/trio.PNG" width="800">

You can [add or remove samples](settings.md#add-or-remove-a-sample) in **Settings**.

## Expand / collapse tracks

Right-click a track to expand or collapse it. Dot tracks switch between two heights. Band tracks expand to show overlapping bands on separate rows.

<img src="../img/before_expansion.PNG" width="800">

<img src="../img/after_expansion.PNG" width="800">

<img src="https://raw.githubusercontent.com/SMD-Bioinformatics-Lund/Documentation-resources/refs/heads/master/gens/expanding.gif" width="800">

## Open the context menu

Click a band to open its details in the side panel.

<img src="../img/annotations.PNG" width="800">

## Annotation tracks

Choose tracks under **Settings → Annotation sources**.

<img src="https://raw.githubusercontent.com/SMD-Bioinformatics-Lund/Documentation-resources/refs/heads/master/gens/multiple_annotation_tracks.gif" width="800">

Use **Color tracks by** to shade corresponding regions in other tracks.

<img src="https://raw.githubusercontent.com/SMD-Bioinformatics-Lund/Documentation-resources/refs/heads/master/gens/mimisbrunnr.gif" width="800">

## Rearrange tracks

Drag a track by its Y-axis (the gray box on the left) or use the arrows in **Settings**.

<img src="https://raw.githubusercontent.com/SMD-Bioinformatics-Lund/Documentation-resources/refs/heads/master/gens/dragging.gif" width="800">

## Adjust track heights

Adjust [track heights](settings.md#collapsing-tracks-and-changing-track-heights) in **Settings**.

<img src="https://raw.githubusercontent.com/SMD-Bioinformatics-Lund/Documentation-resources/refs/heads/master/gens/changing_height.gif" width="800">

## Highlights

Press **M** or click the pencil to enter marker mode. Drag across a region to highlight it across all tracks.

<img src="https://raw.githubusercontent.com/SMD-Bioinformatics-Lund/Documentation-resources/refs/heads/master/gens/add_highlights.gif" width="800">

Hover over a highlight and click **X** to remove it, or remove it in **Settings**.

<img src="https://raw.githubusercontent.com/SMD-Bioinformatics-Lund/Documentation-resources/refs/heads/master/gens/remove_highlights.gif" width="800">

To return to a region, click the arrow next to it under **Settings → Highlights**.

<img src="https://raw.githubusercontent.com/SMD-Bioinformatics-Lund/Documentation-resources/refs/heads/master/gens/navigate_highlights.gif" width="800">

## Hide and show tracks

Hide tracks in the track menu or in **Settings**. Use **Settings** to show them again.

<img src="https://raw.githubusercontent.com/SMD-Bioinformatics-Lund/Documentation-resources/refs/heads/master/gens/hide_unhide.gif" width="800">


