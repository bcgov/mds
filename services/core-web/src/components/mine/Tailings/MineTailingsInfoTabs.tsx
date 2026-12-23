import React, { FC, useEffect, useState } from "react";
import { Divider, Tabs } from "antd";
import { fetchTsfsByMineGuid, getTsfsByMineGuid } from "@mds/common/redux/slices/tailingsSlice";
import {
  getConsequenceClassificationStatusCodeOptionsHash,
  getITRBExemptionStatusCodeOptionsHash,
  getTSFOperatingStatusCodeOptionsHash,
} from "@mds/common/redux/selectors/staticContentSelectors";
import { getMineReports, getReportsPageData } from "@mds/common/redux/selectors/reportSelectors";
import { getMineById } from "@mds/common/redux/selectors/mineSelectors";
import * as Strings from "@mds/common/constants/strings";
import DamsPage from "@mds/common/components/tailings/dam/DamsPage";
import MineReportTable from "@/components/mine/Reports/MineReportTable";
import MineTailingsMap from "@/components/maps/MineTailingsMap";
import MineTailingsTable from "@/components/mine/Tailings/MineTailingsTable";
import AddButton from "@/components/common/buttons/AddButton";
import LoadingWrapper from "@/components/common/wrappers/LoadingWrapper";
import { SMALL_PIN, SMALL_PIN_SELECTED } from "@/constants/assets";
import TailingsSummaryPageWrapper from "./TailingsSummaryPageWrapper";
import { IMine, IMineReport } from "@mds/common/interfaces";
import { userHasRole } from "@mds/common/redux/selectors/authenticationSelectors";
import { USER_ROLES } from "@mds/common/constants/environment";
import ResponsivePagination from "@mds/common/components/common/ResponsivePagination";
import { useAppDispatch, useAppSelector } from "@mds/common/redux/rootState";
import { useHistory, useParams } from "react-router-dom";
import { ADD_TAILINGS_STORAGE_FACILITY } from "@/constants/routes";
import { resetForm } from "@mds/common/redux/utils/helpers";
import { FORM } from "@mds/common/constants/forms";
import { deleteMineReport, fetchMineReports } from "@mds/common/redux/slices/reportSlice";

/**
 * @class  MineTailingsInfoTabs - all tenure information related to the mine.
 */

interface MineTailingsInfoTabsProps {
  enabledTabs: string[];
}

const defaultParams = {
  mineReportType: Strings.MINE_REPORTS_TYPE.tailingsReports,
};

export const MineTailingsInfoTabs: FC<MineTailingsInfoTabsProps> = (props) => {
  const dispatch = useAppDispatch();
  const history = useHistory();

  const { mineGuid } = useParams<{ mineGuid: string }>();
  const mine: IMine = useAppSelector(getMineById(mineGuid));

  const mineReports: IMineReport[] = useAppSelector(getMineReports);
  const TSFOperatingStatusCodeHash = useAppSelector(getTSFOperatingStatusCodeOptionsHash);
  const consequenceClassificationStatusCodeHash = useAppSelector(
    getConsequenceClassificationStatusCodeOptionsHash
  );
  const itrbExemptionStatusCodeHash = useAppSelector(getITRBExemptionStatusCodeOptionsHash);
  const tailings = useAppSelector(getTsfsByMineGuid(mineGuid)) ?? [];

  const pageData = useAppSelector(getReportsPageData);

  const [isLoaded, setIsLoaded] = useState(false);
  const [params, setParams] = useState({ sort_field: "received_date", sort_dir: "desc" });

  const canEditTSF = useAppSelector(userHasRole(USER_ROLES.role_edit_tsf));

  useEffect(() => {
    Promise.all([
      dispatch(fetchMineReports({ mineGuid, reportsType: defaultParams.mineReportType })),
      dispatch(fetchTsfsByMineGuid(mineGuid)),
    ]).then(() => {
      setIsLoaded(true);
    });
  }, []);

  const handleRemoveReport = (report) => {
    return dispatch(
      deleteMineReport({ mineGuid: report.mine_guid, mineReportGuid: report.mine_report_guid })
    ).then(() =>
      dispatch(
        fetchMineReports({
          mineGuid: report.mine_guid,
          reportsType: defaultParams.mineReportType,
          params: defaultParams,
        })
      )
    );
  };

  const handleReportFilterSubmit = (filterParams) => {
    setParams({ sort_field: filterParams.sort_field, sort_dir: filterParams.sort_dir });
  };

  const onPageChange = (page, per_page) => {
    dispatch(
      fetchMineReports({
        mineGuid,
        reportsType: defaultParams.mineReportType,
        params: {
          ...defaultParams,
          page,
          per_page,
        },
      })
    );
  };

  const navigateToCreateTailings = async (event) => {
    event.preventDefault();
    resetForm(FORM.ADD_TAILINGS_STORAGE_FACILITY);

    const url = ADD_TAILINGS_STORAGE_FACILITY.dynamicRoute(mine.mine_guid);
    history.push(url);
  };

  const tabItems = [
    {
      key: "tsfDetails",
      label: `Tailings Storage Facilities (${tailings.length})`,
      children: <TailingsSummaryPageWrapper />,
    },
    {
      key: "dam",
      label: `Tailings Storage Facilities (${tailings.length})`,
      children: <DamsPage />,
    },
    {
      key: "tsf",
      label: `Tailings Storage Facilities (${tailings.length})`,
      children: (
        <div>
          <br />
          <div className="inline-flex between">
            <h4 className="uppercase">Tailings Storage Facilities</h4>
            {canEditTSF && (
              <AddButton onClick={(event) => navigateToCreateTailings(event)}>Add TSF</AddButton>
            )}
          </div>
          <MineTailingsTable tailings={tailings} isLoaded={isLoaded} canEditTSF={canEditTSF} />
        </div>
      ),
    },
    {
      key: "reports",
      label: "Tailings Reports",
      children: (
        <div>
          <br />
          <h4 className="uppercase">Reports</h4>
          <br />
          <MineReportTable
            isLoaded={isLoaded}
            mineReports={mineReports}
            handleRemoveReport={handleRemoveReport}
            handleTableChange={handleReportFilterSubmit}
            sortField={params.sort_field}
            sortDir={params.sort_dir}
            mineReportType={Strings.MINE_REPORTS_TYPE.codeRequiredReports}
          />
          <div className="center">
            <ResponsivePagination
              onPageChange={onPageChange}
              currentPage={Number(pageData?.current_page)}
              pageTotal={Number(pageData?.total)}
              itemsPerPage={Number(pageData?.items_per_page)}
            />
          </div>
        </div>
      ),
    },
    {
      key: "map",
      label: "Map",
      children: (
        <div>
          <br />
          <h4 className="uppercase">Map</h4>
          <div className="inline-flex">
            <p>
              <img
                src={SMALL_PIN}
                className="icon-sm--img"
                alt="Mine Pin"
                style={{ marginTop: "10px" }}
              />
              Location of Mine Site
            </p>
            <p>
              <img
                src={SMALL_PIN_SELECTED}
                className="icon-sm--img"
                alt="TSF Pin"
                style={{ marginTop: "10px" }}
              />
              Location of TSF
            </p>
          </div>
          <LoadingWrapper condition={isLoaded}>
            <MineTailingsMap
              mine={mine}
              tailings={tailings}
              TSFOperatingStatusCodeHash={TSFOperatingStatusCodeHash}
              consequenceClassificationStatusCodeHash={consequenceClassificationStatusCodeHash}
              itrbExemptionStatusCodeHash={itrbExemptionStatusCodeHash}
            />
          </LoadingWrapper>
        </div>
      ),
    },
  ].filter((tab) => !!props.enabledTabs.includes(tab.key));

  return (
    <div className="tab__content">
      <div>
        <h2>Tailings Storage Facilities</h2>
        <Divider />
      </div>
      {isLoaded && <Tabs type="card" items={tabItems} />}
    </div>
  );
};

export default MineTailingsInfoTabs;
