import { GensSession } from "../../../state/gens_session";
import { HttpError } from "../../../util/fetch";
import { getTrack } from "./create_tracks";

test("distinguishes a Scout build conflict from an empty variant track", async () => {
  const xRange: Rng = [1, 1000];
  const session = {
    pos: { getChromosome: () => "1" },
    profile: { getVariantThreshold: () => 0 },
  } as unknown as GensSession;
  const getVariantBands = jest
    .fn()
    .mockRejectedValueOnce(new HttpError(409, "Scout case uses GRCh38"))
    .mockResolvedValueOnce([]);
  const track = getTrack(
    session,
    { getVariantBands } as unknown as RenderDataSource,
    {
      trackId: "demo-variants",
      trackLabel: "Variants",
      trackType: "variant",
      sample: { sampleId: "demo-sample", caseId: "demo-case", genomeBuild: 37 },
      height: { collapsedHeight: 20 },
      showLabelWhenCollapsed: true,
      isExpanded: false,
      isHidden: false,
    },
    () => {},
    () => {},
    () => {},
    () => [],
    () => xRange,
  );

  await expect(track["getRenderData"]()).resolves.toEqual({
    bands: [],
    notice: "Scout variants unavailable for this genome build",
  });
  await expect(track["getRenderData"]()).resolves.toEqual({ bands: [] });
});
