const app = getApp();

Page({
    data: {
        code: '',
        amount: 0,
        plan: '',
        loading: false,
    },

    onLoad() {
        const o = app.globalData.lastOrder || {};
        if (!o.code) {
            wx.showToast({ title: '订单信息缺失', icon: 'none' });
            setTimeout(() => wx.navigateBack(), 1200);
            return;
        }
        this.setData({ code: o.code, amount: o.amount || 0, plan: o.plan || '' });
    },

    pay() {
        if (this.data.loading) return;
        this.setData({ loading: true });
        wx.request({
            url: app.apiUrl('/api/pay'),
            method: 'POST',
            header: { 'content-type': 'application/json' },
            data: { code: this.data.code },
            success: (res) => {
                const body = res.data || {};
                if (body.ok) {
                    wx.redirectTo({ url: '/pages/result/result?code=' + this.data.code });
                } else {
                    wx.showToast({ title: body.err || '支付失败', icon: 'none' });
                }
            },
            fail: () => wx.showToast({ title: '网络连接失败', icon: 'none' }),
            complete: () => this.setData({ loading: false }),
        });
    },
});
