Page({
    data: {},

    goForm() {
        wx.navigateTo({ url: '/pages/form/form' });
    },

    goQuery() {
        wx.navigateTo({ url: '/pages/result/result' });
    },

    goAbout() {
        wx.navigateTo({ url: '/pages/about/about' });
    },
});
