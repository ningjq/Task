from datetime import UTC, datetime


def utc_now() -> datetime:
    # 项目里所有“当前时间”都从这里取。
    # 好处是以后要改成带时区存储、按用户时区展示时，只改这一处会更容易。
    return datetime.now(UTC).replace(tzinfo=None)
