import React from "react";
import { shallowRender } from "@mds/common/tests/utils/shallowRender";
import { ViewMagazineModal } from "@/components/modalContent/ViewMagazineModal";
import * as MOCK from "@mds/common/tests/mocks/dataMocks";

const props = {
  onSubmit: jest.fn(),
  type: "EXP",
  mine: {},
  explosivesPermit: MOCK.EXPLOSIVES_PERMITS.data.records[0],
};

// TypeError: Cannot read properties of null (reading '_layerAdd')

//       83 |         showCoverageOnHover: false,
//       84 |       });
//     > 85 |       mapRef.current?.addLayer(markerClusterGroupRef.current);
//          |                       ^
//       86 |     }
//       87 |   };
describe("ViewMagazineModal", () => {
  it("renders properly", () => {
    const component = shallowRender(<ViewMagazineModal {...props} />);
    expect(component).toMatchSnapshot();
  });
});
