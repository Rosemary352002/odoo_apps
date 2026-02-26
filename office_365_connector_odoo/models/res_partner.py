# -*- coding: utf-8 -*-
###############################################################################
#
#    Cybrosys Technologies Pvt. Ltd.
#
#    Copyright (C) 2024-TODAY Cybrosys Technologies(<https://www.cybrosys.com>)
#    Author: Dhanya Babu (odoo@cybrosys.com)
#
#    This program is under the terms of the Odoo Proprietary License v1.0 (OPL-1)
#    It is forbidden to publish, distribute, sublicense, or sell copies of the
#    Software or modified copies of the Software.
#
#    THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
#    IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
#    FITNESS FOR A PARTICULAR PURPOSE AND NON INFRINGEMENT. IN NO EVENT SHALL
#    THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM,DAMAGES OR OTHER
#    LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE,ARISING
#    FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER
#    DEALINGS IN THE SOFTWARE.
#
###############################################################################
import requests
import re
import logging
from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
from . import office_connector

_logger = logging.getLogger(__name__)


class ResPartner(models.Model):
    """ Class to inherit res_partner """
    _inherit = "res.partner"

    import_id = fields.Many2one('office.contacts',
                                string="Office Contacts",
                                help="Field to store the imported contact id")
    is_imported_contacts = fields.Boolean(
        compute="_compute_is_imported_contacts", string="Imported Contacts",
        store=True,
        help="Field to indicate that the contact is imported or not")
    office_365_contact = fields.Char(string='Office 365 ID',
                                     help="Field to store the ID of the contact"
                                          " in office 365")
    is_exported_contact = fields.Boolean(string="Exported Contact",
                                         help="Field to indicate that the "
                                              "contact is exported or not")

    automatic_sync_to_office = fields.Boolean(
        string="Auto Sync to Office 365",
        default=True,
        help="Automatically sync changes to Office 365 when this contact is modified"
    )

    def write(self, vals):
        """Override write to sync changes to Office 365"""

        # Fields that should trigger sync to Office 365
        sync_fields = [
            'name', 'email', 'mobile', 'phone', 'street', 'street2',
            'city', 'state_id', 'zip', 'country_id', 'function',
            'comment', 'website'
        ]

        # Check if any sync field is being modified
        should_sync = any(field in vals for field in sync_fields)

        # Call parent write first
        result = super(ResPartner, self).write(vals)

        # If contact should be synced
        if should_sync:
            for partner in self:
                if (partner.is_exported_contact and
                        partner.automatic_sync_to_office and
                        partner.office_365_contact):

                    try:
                        partner._sync_to_office_365(vals)
                    except Exception as e:
                        _logger.warning(
                            f"Failed to sync contact {partner.name} to Office 365: {str(e)}"
                        )


        return result

    def _sync_to_office_365(self, changed_vals):
        """Sync contact changes to Office 365"""

        # Get the most recent connector (regardless of state)
        recent_connector = self.env['office.connector'].search(
            [],
            order='id desc',
            limit=1
        )

        if not recent_connector:
            _logger.warning("No Office 365 connector found")
            return False

        # Check token validity - will auto-redirect if needed
        token_check = recent_connector.check_token_validity()
        if token_check != True:
            _logger.warning("Office 365 token expired, skipping sync")
            return False

        access_token = recent_connector.access_token

        # Office 365 contact update endpoint
        api_url = f'https://graph.microsoft.com/v1.0/me/contacts/{self.office_365_contact}'

        # Build update data based on what changed
        contact_data = {}

        # Name
        if 'name' in changed_vals:
            contact_data['givenName'] = self.name
            contact_data['displayName'] = self.name

        # Email
        if 'email' in changed_vals:
            email = self.email if self.email else 'example@example.com'
            contact_data['emailAddresses'] = [{'address': email}]

        # Mobile phone
        if 'mobile' in changed_vals:
            contact_data['mobilePhone'] = self.mobile if self.mobile else None

        # Business phone
        if 'phone' in changed_vals:
            contact_data['businessPhones'] = [self.phone] if self.phone else []

        # Address - update if any address field changed
        address_fields = ['street', 'street2', 'city', 'state_id', 'zip', 'country_id']
        if any(field in changed_vals for field in address_fields):
            contact_data['homeAddress'] = {
                'street': self.street if self.street else None,
                'city': self.city if self.city else None,
                'state': self.state_id.name if self.state_id else None,
                'countryOrRegion': self.country_id.name if self.country_id else None,
                'postalCode': self.zip if self.zip else None
            }

        # Job title
        if 'function' in changed_vals:
            contact_data['jobTitle'] = self.function if self.function else None

        # Notes/Comments
        if 'comment' in changed_vals:
            contact_data['personalNotes'] = re.sub(
                r'<.*?>', '', self.comment
            ) if self.comment else None

        # Website
        if 'website' in changed_vals:
            contact_data['businessHomePage'] = self.website if self.website else None

        # Only sync if there's actually data to update
        if not contact_data:
            return True

        # Setting up the headers
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json"
        }

        # PATCH request to update the contact
        response = requests.patch(api_url, json=contact_data, headers=headers)

        if response.status_code == 200:
            _logger.info(f"✓ Successfully synced {self.name} to Office 365")
            return True
        else:
            _logger.error(
                f"✗ Failed to sync {self.name} to Office 365. "
                f"Status: {response.status_code}, Response: {response.text}"
            )
            return False

    def action_export_current_contact(self):
        """ Function to export single contact into office 365 """
        # Get the most recent connector (regardless of state)
        recent_connector = self.env['office.connector'].search(
            [],
            order='id desc',
            limit=1
        )

        if not recent_connector:
            raise ValidationError(_("No Office 365 connector found. Please create one first."))

        # CHECK TOKEN VALIDITY FIRST - will auto-redirect to OAuth if expired
        token_check = recent_connector.check_token_validity()
        if token_check != True:
            return token_check

        access_token = recent_connector.access_token

        if not self.email:
            email = 'example@example.com'
        else:
            email = self.email

        api_url = 'https://graph.microsoft.com/v1.0/me/contacts'

        # Contact data to be created
        contact_data = {
            "givenName": self.name,
            "displayName": self.name,
            "emailAddresses": [{"address": email}],
            "homeAddress": {
                'street': self.street if self.street else None,
                'city': self.city if self.city else None,
                'state': self.state_id.name if self.state_id else None,
                'countryOrRegion': self.country_id.name if self.country_id else None,
                'postalCode': self.zip if self.zip else None
            },
            'personalNotes': re.sub(r'<.*?>', '', self.comment) if self.comment else None,
            'jobTitle': self.function if self.function else None,
            'mobilePhone': self.mobile if self.mobile else None,
            'businessPhones': [self.phone] if self.phone else []
        }

        # Setting up the headers with the access token
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json"
        }

        if (self.is_exported_contact or self.is_imported_contacts or
                {self.name: self.email} in office_connector.processed_contacts):
            raise ValidationError(_('%s already exists in Office 365' % self.name))

        # POST request to create the contact
        response = requests.post(api_url, json=contact_data, headers=headers)

        if response.status_code == 201:
            # Get the Office 365 contact ID from response
            created_contact = response.json()
            office_365_id = created_contact.get('id')

            # Update the contact with Office 365 ID
            self.write({
                'is_exported_contact': True,
                'office_365_contact': office_365_id,
                'automatic_sync_to_office': True
            })

            if {self.name: self.email} not in office_connector.processed_contacts:
                office_connector.processed_contacts.append({self.name: self.email})

            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'message': 'Exported Successfully. Changes will now auto-sync to Office 365.',
                    'type': 'success',
                    'sticky': False
                }
            }
        else:
            raise ValidationError(
                _('Error in exporting contact: %s' % response.text)
            )


    def action_sync_to_office365(self):
        """Manual sync button - force sync current contact to Office 365"""

        # Get the most recent connector (regardless of state)
        connector = self.env['office.connector'].search([], order="id desc", limit=1)
        if not connector:
            raise ValidationError(_("Office 365 connector not configured."))

        # CHECK TOKEN VALIDITY - will auto-redirect to OAuth if expired
        token_check = connector.check_token_validity()
        if token_check is not True:
            return token_check

        if not self.is_exported_contact:
            raise ValidationError(_("This contact hasn't been exported to Office 365 yet."))

        if not self.office_365_contact:
            raise ValidationError(_("No Office 365 ID found for this contact."))

        # Force sync all fields
        sync_vals = {
            'name': True,
            'email': True,
            'mobile': True,
            'phone': True,
            'street': True,
            'city': True,
            'state_id': True,
            'zip': True,
            'country_id': True,
            'function': True,
            'comment': True,
        }

        result = self._sync_to_office_365(sync_vals)

        if result:
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'message': 'Contact synced to Office 365 successfully!',
                    'type': 'success',
                    'sticky': False
                }
            }
        else:
            raise ValidationError(_("Failed to sync contact to Office 365. Check logs for details"))

    @api.depends('import_id')
    def _compute_is_imported_contacts(self):
        """ Function to compute if the contact is imported """
        for partner in self:
            partner.is_imported_contacts = False
            if partner.import_id:
                partner.is_imported_contacts= True