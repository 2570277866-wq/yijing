const app = getApp();

Page({
    data: {
        name: '',
        gender: '男',
        date: '1990-01-01',
        time: '12:00',
        cities: ['湖南安化', '湖南益阳', '湖南长沙', '北京', '上海', '广州', '深圳',
                 '武汉', '成都', '西安', '杭州', '南京', '重庆', '郑州', '天津', '其他'],
        cityLng: [111.2, 112.4, 113.0, 116.4, 121.5, 113.3, 114.1,
                  114.3, 104.1, 108.9, 120.2, 118.8, 106.5, 113.6, 117.2, 120.0],
        cityIndex: 0,
        wants: ['综合参考', '事业方向', '财务参考', '感情生活', '健康', '学业'],
        wantIndex: 0,
        plans: ['深度分析', '年度参考', '单项分析'],
        prices: [298, 168, 98],
        planIndex: 0,
        loading: false,
    },

    onName(e) { this.setData({ name: e.detail.value }); },
    setGender(e) { this.setData({ gender: e.currentTarget.dataset.v }); },
    onDate(e) { this.setData({ date: e.detail.value }); },
    onTime(e) { this.setData({ time: e.detail.value }); },
    onCity(e) { this.setData({ cityIndex: Number(e.detail.value) }); },
    onWant(e) { this.setData({ wantIndex: Number(e.detail.value) }); },
    onPlan(e) { this.setData({ planIndex: Number(e.detail.value) }); },

    submit() {
        if (this.data.loading) return;
        const d = this.data;
        const [y, m, day] = d.date.split('-').map(Number);
        const [hh, mm] = d.time.split(':').map(Number);

        this.setData({ loading: true });
        wx.request({
            url: app.apiUrl('/api/client-order'),
            method: 'POST',
            header: { 'content-type': 'application/json' },
            data: {
                input: {
                    year: y, month: m, day: day,
                    hour: hh, minute: mm,
                    gender: d.gender,
                    longitude: d.cityLng[d.cityIndex],
                    use_true_solar: true,
                },
                name: d.name,
                want: d.wants[d.wantIndex],
                plan: d.plans[d.planIndex],
            },
            success: (res) => {
                const body = res.data || {};
                if (body.ok) {
                    app.globalData.lastOrder = body;
                    wx.navigateTo({ url: '/pages/pay/pay' });
                } else {
                    wx.showToast({ title: body.err || '提交失败', icon: 'none' });
                }
            },
            fail: () => {
                wx.showToast({ title: '网络连接失败', icon: 'none' });
            },
            complete: () => this.setData({ loading: false }),
        });
    },
});
