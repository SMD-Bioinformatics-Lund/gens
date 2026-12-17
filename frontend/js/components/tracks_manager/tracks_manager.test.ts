import { GensSession } from "../../state/gens_session";
import { ChromosomeView } from "./chromosome_view";
import { TrackView } from "./track_view";
import { TracksManager } from "./tracks_manager";

test("refreshes tracks when a search opens a chromosome selected in the overview", async () => {
  let overview = false;
  let chrom: Chromosome = "1";
  const session = {
    getChromViewActive: () => overview,
    pos: { getChromosome: () => chrom },
  } as GensSession;
  const manager = new TracksManager();
  const render = jest.fn();
  manager.trackView = Object.assign(new TrackView(), {
    initialize: jest.fn(),
    render,
  });
  manager.chromosomeView = Object.assign(new ChromosomeView(), {
    initialize: jest.fn(),
    render: jest.fn(),
  });
  await manager.initializeTrackView(
    jest.fn(),
    {},
    jest.fn(),
    {} as RenderDataSource,
    session,
  );

  manager.render({});
  overview = true;
  manager.render({});
  chrom = "2";
  manager.render({ chromosomeChange: true, reloadData: true });
  overview = false;
  const search = {
    chromosomeChange: false,
    positionOnly: true,
    reloadData: true,
  };
  manager.render(search);
  expect(render).toHaveBeenLastCalledWith({
    ...search,
    chromosomeChange: true,
  });

  manager.render(search);
  expect(render).toHaveBeenLastCalledWith(search);
});
