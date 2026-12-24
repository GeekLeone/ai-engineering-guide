# 六轮对话。助手的回复和每轮的用量是用 deepseek-flash 实际录到的。
# 这里不联网，只演示属于你的程序的那一半：历史怎么存，每一轮发什么，失败了怎么办。
SYSTEM = "你是公司 IT 服务台的助手，只回答和账号、权限、办公设备、网络有关的问题，别的问题礼貌地说明帮不上。回答不超过三句话。"
# 每项依次是：用户说的话，助手的回复，这一轮输入的 token 数，输出的 token 数
TURNS = [
    ("我叫林然，在市场部，工号 1024。我的电脑连不上公司 Wi-Fi。",
     "林然你好，请先确认电脑的 Wi-Fi 是否已开启，并尝试重新连接公司网络（可先忘记该网络再重连）。如果仍连不上，请告诉我电脑屏幕上显示的报错信息，我帮你进一步排查。",
     61, 51),
    ("重启过了，还是不行。",
     "请告诉我电脑上显示的具体报错信息（比如“无法连接到此网络”或需要认证等），以及你所在楼层和工位号，我帮你判断是账号权限还是网络覆盖问题。",
     122, 42),
    ("用手机热点可以上网。",
     "手机热点能上网说明电脑网卡正常，问题多半出在公司 Wi-Fi 的认证或覆盖上。请把电脑上的具体报错信息发给我，并告知楼层和工位号，我来帮你排查。",
     174, 46),
    ("那我该找谁处理？",
     "请先联系市场部所在楼层的 IT 现场支持，或拨打服务台电话报修，并提供工号 1024、楼层和工位号。若确认是网络覆盖问题，会转给网络组处理。",
     230, 48),
    ("连接的时候提示“无法获取 IP 地址”。",
     "“无法获取 IP 地址”通常是 DHCP 分配失败或该区域网络异常，建议先换一个 Wi-Fi 接入点试试。若仍不行，请报修时说明此报错、工号 1024 及楼层工位号，让网络组排查。",
     292, 59),
    ("好，我先按你说的试试。",
     "好的，试完如果还有问题，随时把结果和报错信息告诉我。",
     362, 17),
]


def trim(history, keep):
    """只保留系统提示词和最近 keep 轮对话。一轮是一条 user 加一条 assistant。"""
    return history[:1] + history[1:][-2 * keep:]


def plan(status):
    """请求失败之后怎么办。返回（要不要重试，理由）。"""
    if status in (429, 500, 503):
        return True, "服务端忙或临时出错，等一会儿再发"
    if status in (400, 422):
        return False, "请求本身写错了，重发一百次也一样"
    if status in (401, 402):
        return False, "密钥不对或余额不足，要人来处理"
    return False, "没见过的状态码，先不重试，记下来"


history = [{"role": "system", "content": SYSTEM}]
total = 0
for number, (said, answer, used_in, used_out) in enumerate(TURNS, 1):
    history.append({"role": "user", "content": said})
    sent = len(history)                      # 这一轮发出去的消息条数：全部历史
    history.append({"role": "assistant", "content": answer})
    total += used_in
    print(f"第 {number} 轮　发送 {sent:>2} 条消息　输入 {used_in:>3} token　输出 {used_out} token")

whole = TURNS[-1][2] + TURNS[-1][3]          # 最后一轮的输入加输出，就是整段对话的长度
print(f"六轮输入合计 {total} token，整段对话本身只有 {whole} token")

step = (TURNS[-1][2] - TURNS[0][2]) / (len(TURNS) - 1)
fifty = sum(TURNS[0][2] + step * n for n in range(50))
print(f"每轮输入比上一轮多 {step:.0f} token 左右。照这样聊到第 50 轮，输入合计约 {fifty:.0f} token")

short = trim(history, 2)
print(f"\n只保留最近两轮：{len(history)} 条消息剩下 {len(short)} 条")
for message in short[1:]:
    if message["role"] == "user":
        print("    留下的用户消息：" + message["content"])
print("    名字和部门还在吗：", any("林然" in message["content"] for message in short))

print()
for status in (400, 401, 429, 503):
    retry, why = plan(status)
    print(f"状态码 {status}　{'重试' if retry else '不重试'}　{why}")
assert total == 1241 and len(short) == 5
