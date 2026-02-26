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
#    THE SOFTWARE IS PROVIDED “AS IS”, WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
#    IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
#    FITNESS FOR A PARTICULAR PURPOSE AND NON INFRINGEMENT. IN NO EVENT SHALL
#    THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM,DAMAGES OR OTHER
#    LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE,ARISING
#    FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER
#    DEALINGS IN THE SOFTWARE.
#
###############################################################################
import pytz
import requests
import re
from datetime import datetime, timedelta
from odoo import api, fields, models
from odoo.exceptions import ValidationError
from . import office_connector


class CrmLead(models.Model):
    """Inherited crm_lead to override the create function"""
    _inherit = "crm.lead"

    @api.model
    def create(self, vals):
        """ Overriding create function to do some operations like create
        customer and events in the office 365 """
        res = super(CrmLead, self).create(vals)
        for lead in res:
            office365_api_url = 'https://graph.microsoft.com/v1.0'
            # Sending a GET request to Office 365's API
            response = requests.get(office365_api_url)
            if response.status_code == 200:
                partner_id = lead.partner_id
                email = lead.email_from
                if partner_id:
                    try:
                        # Office 365 API endpoint and authentication logic
                        recent_connector = self.env['office.connector'].search([])[-1]
                        access_token = recent_connector.access_token
                        partner_record = self.env['res.partner'].browse(
                            partner_id.id)
                        if not email:
                            email = 'example@example.com'
                        # Contact data to be created
                        contact_data = {
                            "givenName": partner_record.name,
                            "emailAddresses": [
                                {
                                    "address": email,
                                }
                            ],
                            "homeAddress": {
                                'street': partner_record.street if partner_record.street else None,
                                'city': partner_record.city if partner_record.city else None,
                                'state': partner_record.state_id.name if partner_record.state_id else None,
                                'countryOrRegion': partner_record.country_id.name
                                if partner_record.country_id else None,
                                'postalCode': partner_record.zip if partner_record.zip else None
                            },
                            'personalNotes': re.sub(r'<.*?>', '',
                                                    partner_record.comment) if partner_record.comment else None,
                            'jobTitle': partner_record.function if partner_record.function else None,
                            'mobilePhone': partner_record.mobile if partner_record.mobile else None
                        }
                        # Setting up the headers with the access token
                        headers = {
                            "Authorization": f"Bearer {access_token}",
                            "Content-Type": "application/json"
                        }
                        if ({partner_record.name: email} not in
                            office_connector.processed_contacts) or not partner_record.is_exported_contact:
                            office_connector.processed_contacts.append(
                                {partner_record.name: email})
                            partner_record.is_exported_contact = True
                            # POST request to create the contact
                            api_url = \
                                'https://graph.microsoft.com/v1.0/me/contacts'
                            response = requests.post(
                                api_url, json=contact_data, headers=headers)
                            if response.status_code == 201:
                                # Contact created successfully
                                message = ("Contact created in office 365 "
                                           "successfully. Now you can track "
                                           "customer from office 365")
                                lead.message_post(body=message)
                            else:
                                message = ("Failed to create the contact in "
                                           "Office 365")
                                lead.message_post(body=message,
                                                  subject="Contact Creation "
                                                          "Error")
                        # Calculating tomorrow's datetime by adding one day
                        tomorrow_datetime = fields.Datetime.now() + timedelta(
                            days=1)
                        tomorrow_datetime_str = tomorrow_datetime.strftime(
                            "%Y-%m-%dT%H:%M:%S")
                        local_timezone = datetime.now(
                            pytz.utc).astimezone().tzinfo
                        # Creating a calendar event
                        event_data = {
                            "subject": "Customer Meeting",
                            "start": {
                                "dateTime": tomorrow_datetime_str,
                                "timeZone": str(local_timezone)
                            },
                            "end": {
                                "dateTime": tomorrow_datetime_str,
                                "timeZone": str(local_timezone)
                            },
                            "body": {
                                "contentType": "HTML",
                                "content": f"Customer meeting about "
                                           f"{lead.name} with "
                                           f"{partner_record.name}"
                            }
                        }
                        api_url = 'https://graph.microsoft.com/v1.0/me/events'
                        response = requests.post(api_url, json=event_data,
                                                 headers=headers)
                        if response.status_code == 201:
                            # Calendar event created successfully
                            message = ("Calendar event created in office 365 "
                                       "successfully. Meet the customer and "
                                       "create an opportunity")
                            lead.message_post(body=message)
                        else:
                            message = ("Failed to create the calendar event in"
                                       "Office 365")
                            lead.message_post(body=message,
                                              subject="Event Creation Error")
                    except Exception as e:
                        raise ValidationError("Error connecting to Office 365")
        return res
