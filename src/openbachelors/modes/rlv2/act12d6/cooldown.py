"""act12d6 刻俄柏的灰蕈迷境: the 灰蕈迷雾驱散时间 after a run, in which no new one starts."""

# PRTS: 冒险结束后将有一分钟左右
SECONDS = 60


def mist_refusal(player_data, timestamp):
    ended = player_data["rlv2"]["outer"]["act12d6"]["record"]["last"]
    if 0 <= timestamp - ended < SECONDS:
        return "灰蕈迷雾尚未驱散，请稍后再开始新的冒险"
