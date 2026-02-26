/** @odoo-module **/
import publicWidget from "@web/legacy/js/public/public_widget";
import { rpc } from "@web/core/network/rpc";

publicWidget.registry.CustomerReviewProduct = publicWidget.Widget.extend({
    selector: '.master',

    events: {
        'mouseover .star': '_ReviewHover',
        'mouseout .star': '_ReviewOut',
        'click .stars-box .star': '_SubmitReview',
        'input .feedback-input': '_saveCommentToSession',  // Changed from 'blur' to 'input'
        'change .feedback-input': '_saveCommentToSession', // Also trigger on change
    },

    _ReviewHover(ev) {
        const onStar = parseInt(ev.target.dataset.value, 10);
        this.el.querySelectorAll(".star").forEach((star, i) => {
            star.classList.toggle("hover", i < onStar);
        });
    },

    _ReviewOut() {
        this.el.querySelectorAll(".star").forEach(s => s.classList.remove("hover"));
    },

    async _SubmitReview(ev) {
        const onStar = parseInt(ev.target.dataset.value, 10);
        const message = ev.target.dataset.message;

        // Update UI
        this.el.querySelectorAll(".star").forEach((star, i) => {
            star.classList.toggle("selected", i < onStar);
        });

        // Store values
        this.$('.rate-value').val(onStar);
        this.$('.rating_msg').val(message);
        this.$('.status-msg').text(message);

        // Get comment if exists
        const comment = this.$('.feedback-input').val() || '';

        // Save to session immediately
        try {
            await rpc("/customer/review/session", {
                rating: onStar.toString(),  // Convert to string
                comment: comment
            });
            console.log('Rating saved:', onStar, 'Comment:', comment);
        } catch (error) {
            console.error('Failed to save rating:', error);
        }
    },

    async _saveCommentToSession() {
        const rating = this.$('.rate-value').val();
        const comment = this.$('.feedback-input').val() || '';

        // Only save if rating is selected
        if (!rating) {
            console.log('No rating selected yet');
            return;
        }

        // Save both rating and comment
        try {
            await rpc("/customer/review/session", {
                rating: rating.toString(),  // Ensure string
                comment: comment,
            });
            console.log('Feedback saved - Rating:', rating, 'Comment:', comment);
        } catch (error) {
            console.error('Failed to save feedback:', error);
        }
    },
});















///** @odoo-module **/
//import publicWidget from "@web/legacy/js/public/public_widget";
//import { rpc } from "@web/core/network/rpc";
//
//publicWidget.registry.CustomerReviewProduct = publicWidget.Widget.extend({
//    selector: '.master',
//
//    events: {
//        'mouseover .star': '_ReviewHover',
//        'mouseout .star': '_ReviewOut',
//        'click .stars-box .star': '_SubmitReview',
//        'blur input[name="comment"]': '_saveCommentToSession',
//    },
//
//    _ReviewHover(ev) {
//        const onStar = parseInt(ev.target.dataset.value, 10);
//        this.el.querySelectorAll(".star").forEach((star, i) => {
//            star.classList.toggle("hover", i < onStar);
//        });
//    },
//
//    _ReviewOut() {
//        this.el.querySelectorAll(".star").forEach(s => s.classList.remove("hover"));
//    },
//
//    _SubmitReview(ev) {
//        const onStar = parseInt(ev.target.dataset.value, 10);
//        const message = ev.target.dataset.message;
//
//        this.el.querySelectorAll(".star").forEach((star, i) => {
//            star.classList.toggle("selected", i < onStar);
//        });
//
//        this.$('.rate-value').val(onStar);
//        this.$('.rating_msg').val(message);
//        this.$('.status-msg').text(message);
//
//        rpc("/customer/review/session", { rating: onStar });
//    },
//
//    _saveCommentToSession() {
//        const rating = this.$('.rate-value').val();
//        const comment = this.$('input[name="comment"]').val();
//        if (!rating || !comment) return;
//
//        rpc("/customer/review/session", {
//            rating: rating,
//            comment: comment,
//        });
//    },
//});
