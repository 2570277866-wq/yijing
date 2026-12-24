# -*- coding: utf-8 -*-
"""
支付模块（当前为 mock，预留微信支付骨架）

现实约束：
    微信支付需要「企业资质 + 商户号 + APIv3密钥 + 证书」，个人主体无法申请。
    所以本模块先实现「模拟支付」把业务流程跑通，微信支付部分留骨架。

切换方式：
    1. 拿到商户号后，填 WECHAT_CONFIG
    2. 把 WECHAT_ENABLED 设为 True
    3. 实现 create_wechat_payment / verify_wechat_callback 里的 TODO
    4. 在小程序端调用 wx.requestPayment

业务流程：
    下单（unpaid）→ 支付 → 已支付（pending 待排盘/审核）→ 定稿（approved）→ 交付
"""

import datetime
import hashlib
import os

# 套餐价目（可分档，单位：元）
PRICE_PLANS = {
    "深度分析": 298,
    "年度参考": 168,
    "单项分析": 98,
}

# 微信支付配置（预留，拿到资质后填）
WECHAT_CONFIG = {
    "appid": os.environ.get("WX_APPID", ""),
    "mchid": os.environ.get("WX_MCHID", ""),
    "api_v3_key": os.environ.get("WX_APIV3_KEY", ""),
    "serial_no": os.environ.get("WX_SERIAL_NO", ""),
    "notify_url": os.environ.get("WX_NOTIFY_URL", ""),
}
WECHAT_ENABLED = bool(WECHAT_CONFIG["appid"] and WECHAT_CONFIG["mchid"])


def get_amount(plan):
    """按套餐名取金额。未知套餐给默认价。"""
    return PRICE_PLANS.get(plan, 168)


def create_payment(order):
    """创建支付单，返回给前端调起支付所需的参数。

    mock 模式：返回一个本地确认页链接。
    微信模式：返回 wx.requestPayment 需要的 timeStamp/nonceStr/package/signType/paySign。
    """
    amount = order.get("amount") or 0
    if WECHAT_ENABLED:
        # TODO: 调微信统一下单 API（/v3/pay/transactions/jsapi）
        # 需要：appid、mchid、description、out_trade_no、notify_url、amount、payer.openid
        # 返回预支付ID后的签名参数
        raise NotImplementedError("微信支付需配置商户号与证书后实现")

    return {
        "provider": "mock",
        "amount": amount,
        "out_trade_no": order["id"],
        "confirm_url": "/pay/confirm?code=%s" % order["code"],
        "note": "模拟支付：点击即视为支付成功（正式环境将调起微信支付）",
    }


def mock_pay(order):
    """模拟支付成功。返回交易号。"""
    txn = "MOCK" + datetime.datetime.now().strftime("%Y%m%d%H%M%S") \
          + hashlib.md5(order["id"].encode()).hexdigest()[:6].upper()
    return txn


def verify_wechat_callback(headers, body):
    """校验微信支付回调（预留骨架）。

    正式实现要做：
        1. 验签（APIv3 证书 + 平台证书）
        2. 解密 resource（AEAD_AES_256_GCM）
        3. 校验 amount.total 与订单一致
        4. 幂等处理（同一 transaction_id 只处理一次）
    """
    raise NotImplementedError(
        "微信支付回调需配置：APIv3密钥、商户私钥、平台证书序列号。"
        "当前为模拟模式，请走 /api/pay 模拟支付。"
    )


if __name__ == "__main__":
    print("套餐价目：")
    for k, v in PRICE_PLANS.items():
        print("  %s: ¥%d" % (k, v))
    print("微信支付已配置：", WECHAT_ENABLED)
