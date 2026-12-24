# -*- coding: utf-8 -*-
"""
通知模块（站内信箱 + 预留短信/微信公众号）

当前实现：
    通知写入订单的 notifications 数组（客户在结果页能看到），同时打印到控制台。
    这样「结果出来了」这件事客户第一时间就能看到，不需要额外成本。

预留扩展：
    - 短信：接阿里云/腾讯云短信，填 AccessKey 即可
    - 微信订阅消息：小程序里让用户订阅一次性消息，服务端调 subscribeMessage.send
    - 服务号模板消息：需认证服务号

事件类型：
    paid        支付成功（给客户）
    submitted   新订单待处理（给你自己）
    delivered   报告已出（给客户）
    reminder    催单（给你自己）
"""

import datetime
import os

# 预留配置
SMS_CONFIG = {
    "access_key": os.environ.get("SMS_AK", ""),
    "secret": os.environ.get("SMS_SK", ""),
    "sign_name": os.environ.get("SMS_SIGN", ""),
    "template_code": os.environ.get("SMS_TPL", ""),
}
SMS_ENABLED = bool(SMS_CONFIG["access_key"] and SMS_CONFIG["secret"])


def _now():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def notify(order_id, event, message, to="customer"):
    """发送一条通知。

    order_id: 订单号
    event:    paid / submitted / delivered / reminder
    message:  通知正文
    to:       customer（给客户）/ master（给你自己）

    返回通知记录 dict。
    """
    import order_store  # 延迟导入避免循环

    rec = {
        "time": _now(),
        "event": event,
        "to": to,
        "message": message,
        "channels": ["inbox"],   # 站内信箱（一定成功）
    }

    # 预留：短信
    if to == "customer" and SMS_ENABLED:
        try:
            # TODO: 调短信 API
            # rec["channels"].append("sms")
            pass
        except Exception as e:
            rec["sms_error"] = str(e)

    # 预留：微信订阅消息
    # if WECHAT_ENABLED: 调 subscribeMessage.send

    # 写入订单
    o = order_store.get_order(order_id)
    if o is not None:
        order_store.update_order(order_id, notifications=(o.get("notifications") or []) + [rec])

    # 控制台输出（本地开发可见）
    print("[通知] %s → %s(%s)：%s" % (event, to, order_id, message))
    return rec


def notify_paid(order_id, amount):
    return notify(order_id, "paid", "支付成功（¥%d），我们已开始为您排盘。" % amount)


def notify_submitted(order_id, name):
    return notify(order_id, "submitted", "新订单：%s，请尽快处理。" % (name or "匿名"),
                  to="master")


def notify_delivered(order_id, name):
    return notify(order_id, "delivered",
                  "%s，您的命理报告已出具，凭查询码即可查看。" % (name or "您好"))


if __name__ == "__main__":
    print("短信已配置：", SMS_ENABLED)
    print("事件类型：paid / submitted / delivered / reminder")
