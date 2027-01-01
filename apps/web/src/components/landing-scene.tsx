import "server-only";
import { renderScene, VIEW } from "@resana/ui/iso/engine";
import { LandingControls, type Props } from "./landing-controls";
import { scene } from "./landing-model";

// Pass the finished SVG through the server boundary. The browser only needs to
// attach interaction to the existing paths, not generate the HTML a second time.
const markup = { __html: renderScene(scene) };

export function HiringScene(props: Props) {
  return (
    <LandingControls
      {...props}
      illustration={
        <svg
          aria-hidden
          className="iso-scene"
          viewBox={`0 0 ${VIEW[0]} ${VIEW[1]}`}
          dangerouslySetInnerHTML={markup}
        />
      }
    />
  );
}
