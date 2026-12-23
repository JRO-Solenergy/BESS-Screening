from datetime import timedelta

import pandas as pd
from sqlalchemy import select, func, and_, text
from collections import defaultdict
from typing import Type

from modules.core.orm_templates.Solar import getSolarEntity
from modules.statistics.enums.DeviceTypeEnum import DeviceTypeEnum
from utilities.SQLAlchemyObjects import getSTDSession
from utilities.SQLAlchemyEngines import std_engine
from modules.core.orm_templates.Consumption import getConsumptionEntity, Consumption
from modules.core.orm_templates.Devices import Devices
from modules.core.orm_templates.Site import Site


def get_bess_feasible_sites(session):
    """
    Gets sites with both consumption and solar monitoring
    """
    bess_feasible_sites = (
        select(Devices.site_id.label("site_id"))
        .where(
            and_(
                Devices.type.in_(["solar", "consumption"]),
                Devices.site_id != 41
            )
        )
        .group_by(Devices.site_id)
        .having(func.count(func.distinct(Devices.type)) == 2)
    )
    df = pd.read_sql_query(bess_feasible_sites, session.bind)
    df.to_csv("bess_sites.csv", index=False)
    return df

def get_sites_with_data_today(site_id: int, session):
    devices = session.execute(
        select(Devices.id, Devices.table_name)
        .where(
            and_(
                Devices.type == DeviceTypeEnum.CONSUMPTION,
                Devices.site_id == site_id
            )
        )
    ).all()

    id_per_table = defaultdict(list)
    for device_id, table_name in devices:
        id_per_table[table_name].append(device_id)

    for table_name, device_ids in id_per_table.items():
        table = getConsumptionEntity(table_name)
        query = select(
            table.Datetime,
            table.meter_id,
            table.kw_tot,
            table.kwh_tot
        ).where(
            and_(
                table.meter_id.in_(device_ids),
                table.Datetime >= func.utc_timestamp() - text("INTERVAL 7 DAY"),
                table.Datetime <= func.utc_timestamp()
            )
        )
        has_data = session.scalar(select(query.exists()))
        if has_data:
            return True
    return False

def get_sites_with_active_consumption(site_id: int, session):
    devices = session.execute(
        select(Devices.id, Devices.table_name)
        .where(
            and_(
                Devices.type == DeviceTypeEnum.CONSUMPTION,
                Devices.site_id == site_id
            )
        )
    ).all()

    id_per_table = defaultdict(list)
    for device_id, table_name in devices:
        id_per_table[table_name].append(device_id)

    frames = []
    for table_name, device_ids in id_per_table.items():
        table = getConsumptionEntity(table_name)
        query = select(
            table.Datetime,
            table.meter_id,
            table.kw_tot,
            table.kwh_tot
        ).where(
            and_(
                table.meter_id.in_(device_ids),
                table.Datetime <= func.utc_timestamp()
            )
        )
        df = pd.read_sql_query(query, session.bind)
        frames.append(df)
    return pd.concat(frames, ignore_index=True)

def get_sites_with_active_generation(site_id: int, session):
    devices = session.execute(
        select(Devices.id, Devices.table_name)
        .where(
            and_(
                Devices.type == DeviceTypeEnum.SOLAR,
                Devices.site_id == site_id
            )
        )
    ).all()
    id_per_table = defaultdict(list)
    for device_id, table_name in devices:
        id_per_table[table_name].append(device_id)

    frames = []
    for table_name, device_ids in id_per_table.items():
        table = getSolarEntity(table_name)
        query = select(
            table.Datetime,
            table.meter_id,
            table.kw_tot,
            table.kwh_tot
        ).where(
            and_(
                table.meter_id.in_(device_ids),
                table.Datetime <= func.utc_timestamp()
            )
        )
        df = pd.read_sql_query(query, session.bind)
        frames.append(df)
    return pd.concat(frames, ignore_index=True)

def get_site_name(site_ids, session):
    query = select(Site.id, Site.name).where(Site.id.in_(site_ids))
    df = pd.read_sql_query(query, session.bind)
    return df


if __name__ == "__main__":
    sites_to_add_generation = [29, 56]
    with getSTDSession() as session:
        # df = get_bess_feasible_sites(session)
        # site_ids = df.site_id.unique()
        # site_ids_with_data = []
        # for site_id in site_ids:
        #     if get_sites_with_data_today(site_id, session):
        #         site_ids_with_data.append(site_id)
        # print(site_ids_with_data)
        # site_names = get_site_name(site_ids_with_data, session)
        # site_names.to_csv("site_names.csv", index=False)

        for site_id in site_ids_with_data:
            df = get_sites_with_active_consumption(site_id, session)
            df.to_csv(f"demand_data/{site_id}.csv", index=False)

        df = get_sites_with_data_today(df, session)
        for site in sites_to_add_generation:
            df = get_sites_with_active_generation(site, session)
            df.to_csv(f"generation_data/{site}.csv", index=False)
