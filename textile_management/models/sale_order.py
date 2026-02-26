# -*- coding: utf-8 -*-
######################################################################################
#
#    Cybrosys Technologies Pvt. Ltd.
#
#    Copyright (C) 2026-TODAY Cybrosys Technologies(<https://www.cybrosys.com>)
#    Author: PRATHYUNNAN R(<https://www.cybrosys.com>)
#
#    This program is under the terms of the Odoo Proprietary License v1.0 (OPL-1)
#    It is forbidden to publish, distribute, sublicense, or sell copies of the Software
#    or modified copies of the Software.
#
#    THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
#    IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
#    FITNESS FOR A PARTICULAR PURPOSE AND NON INFRINGEMENT.
#    IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM,
#    DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE,
#    ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER
#    DEALINGS IN THE SOFTWARE.
#
######################################################################################
from odoo import api, fields, models
from odoo.http import request


class SaleOrder(models.Model):
    """Inherit sale order model to add feedback fields"""
    _inherit = 'sale.order'

    is_textile_sale_order = fields.Boolean(
        string="Is Textile Sale Order",
        help="To check its created from textile module",
        copy=False
    )
    comment = fields.Text(  # Changed from Char to Text
        string='Comment',
        help='The comment provided by the customer.'
    )
    rating = fields.Selection([
        ('0', 'Too Bad'),
        ('1', 'Poor'),
        ('2', 'Average Quality'),
        ('3', 'Nice'),
        ('4', 'Excellent')
    ], string='Rating',
        help='The rating provided by the customer.')

    def _get_and_save_feedback(self):
        """Get feedback from session and save to order"""
        self.ensure_one()

        # Check if we have a web request with session
        if not hasattr(request, "session"):
            return False

        # Get feedback from session
        feedback = request.session.get('checkout_feedback')

        if not feedback:
            return False

        # Don't overwrite if already saved
        if self.comment or self.rating:
            return False

        rating = feedback.get('rating')
        comment = feedback.get('comment', '')

        # Write to order (remove readonly constraint with sudo)
        self.sudo().write({
            'rating': str(rating) if rating else False,
            'comment': comment,
        })



        # Clear session after saving
        try:
            request.session.pop('checkout_feedback', None)
        except:
            pass

        return True

    @api.model
    def create(self, vals):
        """Save feedback when order is created from website"""
        # Create the order first
        order = super().create(vals)

        # Mark as textile order if from website
        if order.website_id:
            order.is_textile_sale_order = True

        # Try to save feedback immediately
        # This catches orders created directly as "sale" (Demo payment, etc.)
        try:
            order._get_and_save_feedback()
        except Exception as e:
            print(f" Could not save feedback on create: {e}")

        return order

    def write(self, vals):
        """Save feedback when order state changes"""
        # Save before calling super
        res = super().write(vals)

        # If state is being set to 'sale', try to save feedback
        if vals.get('state') == 'sale':
            for order in self:
                try:
                    order._get_and_save_feedback()
                except Exception as e:
                    print(f" Could not save feedback on write: {e}")

        return res

    def _action_confirm(self):
        """Save feedback when order is confirmed (backup)"""
        # Try to save feedback before confirming
        for order in self:
            try:
                order._get_and_save_feedback()
            except Exception as e:
                print(f" Could not save feedback on confirm: {e}")

        # Call parent
        res = super()._action_confirm()

        return res